from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict

from .prompts import VERDICT_USER_TEMPLATE
from .state import InvestigationState

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────
# Helper: LLM factory
# ──────────────────────────────────────────────────

def _get_llm():
    """Return Gemini LLM if key is set, otherwise a deterministic mock."""
    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash-001"),
            google_api_key=api_key,
            temperature=0.1,
        )
    # Fallback deterministic mock (no API key needed)
    from langchain_core.language_models.fake import FakeListChatModel

    mock_response = json.dumps(
        {
            "risk_level": "HIGH",
            "recommended_action": "BLOCK",
            "confidence": 0.87,
            "risk_factors": [
                "Transaction significantly above user historical average",
                "Merchant has elevated fraud association score",
                "Late night high-value purchase pattern detected",
            ],
            "matched_patterns": ["CARD_SKIM_001", "LATE_NIGHT_HIGH_001"],
            "investigation_summary": (
                "This transaction exhibits multiple high-risk indicators including "
                "an amount far exceeding the user's historical spending patterns and "
                "a merchant with documented fraud history. "
                "Blocking is recommended pending further verification."
            ),
        }
    )
    return FakeListChatModel(responses=[mock_response] * 100)


# ──────────────────────────────────────────────────
# Node 1: Triage
# ──────────────────────────────────────────────────


def triage_node(state: InvestigationState) -> Dict[str, Any]:
    """Determine investigation depth based on ML score."""
    score = state["ml_score"]
    auto_block_threshold = float(os.getenv("AUTO_BLOCK_THRESHOLD", "0.9"))

    if score >= auto_block_threshold:
        depth = "CRITICAL"
    elif score >= 0.7:
        depth = "HIGH"
    else:
        depth = "MEDIUM"

    logger.info("Triage complete — score=%.3f depth=%s", score, depth)
    return {"investigation_depth": depth}


# ──────────────────────────────────────────────────
# Node 2: Transaction History
# ──────────────────────────────────────────────────


async def transaction_history_node(state: InvestigationState) -> Dict[str, Any]:
    """Query user transaction history and identify anomalies."""
    from tools.transaction_history import (
        analyse_transaction_anomalies,
        get_user_transaction_history,
    )

    tx = state["transaction"]
    user_id = tx.get("user_id", "unknown")
    db_session = state.get("db_session")

    history = await get_user_transaction_history(
        user_id=str(user_id),
        days=90,
        db_session=db_session,
    )

    anomalies = analyse_transaction_anomalies(
        current_amount=float(tx.get("amount", 0)),
        history=history,
    )
    history["anomalies"] = anomalies

    logger.info("History analysis — anomalies: %s", anomalies)
    return {"history_analysis": history}


# ──────────────────────────────────────────────────
# Node 3: Merchant Reputation
# ──────────────────────────────────────────────────


async def merchant_reputation_node(state: InvestigationState) -> Dict[str, Any]:
    """Fetch merchant fraud reputation."""
    from tools.merchant_reputation import get_merchant_reputation

    tx = state["transaction"]
    merchant_id = tx.get("merchant_id", "unknown")
    db_session = state.get("db_session")

    reputation = await get_merchant_reputation(
        merchant_id=str(merchant_id),
        db_session=db_session,
    )

    logger.info(
        "Merchant reputation — risk_score=%.3f cases=%d",
        reputation.get("risk_score", 0),
        reputation.get("fraud_case_count", 0),
    )
    return {"merchant_reputation": reputation}


# ──────────────────────────────────────────────────
# Node 4: Location Analysis
# ──────────────────────────────────────────────────


def location_analysis_node(state: InvestigationState) -> Dict[str, Any]:
    """Check geographic feasibility of transaction."""
    from tools.location_analysis import analyse_location_feasibility

    tx = state["transaction"]

    result = analyse_location_feasibility(
        user_last_latitude=tx.get("user_last_latitude"),
        user_last_longitude=tx.get("user_last_longitude"),
        merchant_latitude=tx.get("merchant_latitude"),
        merchant_longitude=tx.get("merchant_longitude"),
        time_since_last_transaction_minutes=float(
            tx.get("time_since_last_transaction", 60)
        ),
    )

    logger.info(
        "Location analysis — feasible=%s score=%.3f",
        result.get("is_feasible"),
        result.get("feasibility_score", 1.0),
    )
    return {"location_feasibility": result}


# ──────────────────────────────────────────────────
# Node 5: Fraud Pattern KB
# ──────────────────────────────────────────────────


async def fraud_pattern_kb_node(state: InvestigationState) -> Dict[str, Any]:
    """RAG query over ChromaDB fraud pattern knowledge base."""
    from tools.fraud_kb import build_transaction_description, query_fraud_kb

    tx = state["transaction"]
    shap_values = state.get("shap_values", {})
    chromadb_path = state.get("chromadb_path") or os.getenv("CHROMADB_PATH", "./chromadb_data")

    description = build_transaction_description(tx, shap_values)
    patterns = await query_fraud_kb(
        transaction_description=description,
        persist_directory=chromadb_path,
        n_results=3,
    )

    logger.info("KB query — matched %d patterns", len(patterns))
    return {"matched_patterns": patterns}


# ──────────────────────────────────────────────────
# Node 6: Verdict Generation
# ──────────────────────────────────────────────────


async def verdict_generation_node(state: InvestigationState) -> Dict[str, Any]:
    """Synthesise all tool outputs via LLM and produce structured verdict."""
    tx = state["transaction"]
    score = state["ml_score"]
    shap_values = state.get("shap_values", {})
    depth = state.get("investigation_depth", "MEDIUM")
    history = state.get("history_analysis") or {}
    merchant = state.get("merchant_reputation") or {}
    location = state.get("location_feasibility") or {}
    patterns = state.get("matched_patterns") or []

    # Build transaction summary
    tx_summary = (
        f"Amount: ${float(tx.get('amount', 0)):.2f} | "
        f"Category: {tx.get('merchant_category', 'unknown')} | "
        f"Hour: {tx.get('hour_of_day', '?')}:00 | "
        f"International: {tx.get('is_international', False)} | "
        f"Card Present: {tx.get('card_present', True)}"
    )

    # SHAP summary
    top_shap = sorted(shap_values.items(), key=lambda x: abs(x[1]), reverse=True)[:5]
    shap_summary = ", ".join(f"{k}={v:+.3f}" for k, v in top_shap) or "not available"

    # History summary
    if history.get("transaction_count", 0) > 0:
        history_summary = (
            f"User has {history['transaction_count']} transactions in last 90 days. "
            f"Avg: ${history.get('avg_amount', 0):.2f}, Max: ${history.get('max_amount', 0):.2f}. "
            f"Anomalies: {', '.join(history.get('anomalies', ['none']))}"
        )
    else:
        history_summary = "No prior transaction history found."

    # Merchant summary
    merchant_summary = (
        f"Risk score: {merchant.get('risk_score', 0):.2f} | "
        f"Fraud cases: {merchant.get('fraud_case_count', 0)} | "
        f"Category: {merchant.get('risk_category', 'unknown')}"
    )

    # Location summary
    if location.get("location_data_available", False):
        location_summary = (
            f"Distance: {location.get('distance_km', 0):.0f}km | "
            f"Feasible: {location.get('is_feasible', True)} | "
            f"Issues: {', '.join(location.get('anomalies', ['none']))}"
        )
    else:
        location_summary = "Location data not available."

    # Patterns summary
    if patterns:
        patterns_summary = "\n".join(
            f"- {p['pattern_name']} (similarity: {p.get('similarity_score', 0):.2f}, "
            f"severity: {p.get('severity', 'unknown')})"
            for p in patterns
        )
    else:
        patterns_summary = "No similar patterns found."

    prompt = VERDICT_USER_TEMPLATE.format(
        transaction_summary=tx_summary,
        ml_score=score,
        investigation_depth=depth,
        shap_summary=shap_summary,
        history_summary=history_summary,
        merchant_summary=merchant_summary,
        location_summary=location_summary,
        patterns_summary=patterns_summary,
    )

    llm = _get_llm()

    try:
        from langchain_core.messages import HumanMessage

        response = await llm.ainvoke([HumanMessage(content=prompt)])
        content = response.content.strip()

        # Strip markdown code fences if present
        if content.startswith("```"):
            lines = content.split("\n")
            content = "\n".join(
                line for line in lines if not line.startswith("```")
            ).strip()

        verdict = json.loads(content)
    except (json.JSONDecodeError, Exception) as exc:
        logger.error("LLM verdict parsing failed: %s", exc)
        verdict = _fallback_verdict(score, depth, history, merchant, location, patterns)

    logger.info(
        "Verdict — level=%s action=%s confidence=%.2f",
        verdict.get("risk_level"),
        verdict.get("recommended_action"),
        verdict.get("confidence", 0),
    )
    return {"verdict": verdict}


def _fallback_verdict(
    score: float,
    depth: str,
    history: dict,
    merchant: dict,
    location: dict,
    patterns: list,
) -> dict:
    """Rule-based fallback if LLM fails."""
    risk_factors: list[str] = []

    avg = history.get("avg_amount", 0)
    tx_amount = history.get("_current_amount", 0)
    if avg > 0 and tx_amount > avg * 3:
        risk_factors.append(f"Transaction {tx_amount/avg:.1f}x above user average")

    if merchant.get("fraud_case_count", 0) > 20:
        risk_factors.append(
            f"Merchant has {merchant['fraud_case_count']} prior fraud cases"
        )

    if not location.get("is_feasible", True):
        risk_factors.append("Geographic impossibility detected")

    if patterns:
        risk_factors.append(f"Matches fraud pattern: {patterns[0]['pattern_name']}")

    if not risk_factors:
        risk_factors = ["Elevated ML fraud score"]

    if depth == "CRITICAL" or not location.get("is_feasible", True):
        action, level = "BLOCK", "CRITICAL"
    elif depth == "HIGH" or len(risk_factors) >= 3:
        action, level = "BLOCK", "HIGH"
    else:
        action, level = "REVIEW", "MEDIUM"

    return {
        "risk_level": level,
        "recommended_action": action,
        "confidence": round(score, 2),
        "risk_factors": risk_factors,
        "matched_patterns": [p["pattern_name"] for p in patterns[:2]],
        "investigation_summary": (
            f"Transaction flagged with {level} risk level based on ML score of "
            f"{score:.1%} and {len(risk_factors)} risk factors identified during "
            f"automated investigation. Recommended action: {action}."
        ),
    }


# ──────────────────────────────────────────────────
# Node 7: Action
# ──────────────────────────────────────────────────


async def action_node(state: InvestigationState) -> Dict[str, Any]:
    """Execute the recommended action."""
    verdict = state.get("verdict") or {}
    tx = state["transaction"]
    db_session = state.get("db_session")

    action = verdict.get("recommended_action", "REVIEW")
    depth = state.get("investigation_depth", "MEDIUM")

    # Auto-block for CRITICAL
    if depth == "CRITICAL":
        action = "BLOCK"

    # Update transaction status in DB if session available
    if db_session and tx.get("transaction_id"):
        from database.models import TransactionStatus
        from database.repository import update_transaction_status

        status_map = {
            "APPROVE": TransactionStatus.approved,
            "BLOCK": TransactionStatus.blocked,
            "REVIEW": TransactionStatus.under_review,
        }
        new_status = status_map.get(action, TransactionStatus.under_review)
        try:
            import uuid as _uuid

            await update_transaction_status(
                db_session,
                _uuid.UUID(str(tx["transaction_id"])),
                new_status,
            )
        except Exception as exc:
            logger.warning("Failed to update transaction status: %s", exc)

    logger.info("Action taken: %s", action)
    return {"action_taken": action}
