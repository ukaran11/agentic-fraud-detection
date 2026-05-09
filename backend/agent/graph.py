from __future__ import annotations

import logging
import time
from typing import Any, Dict

from langgraph.graph import END, START, StateGraph

from .nodes import (
    action_node,
    fraud_pattern_kb_node,
    location_analysis_node,
    merchant_reputation_node,
    triage_node,
    transaction_history_node,
    verdict_generation_node,
)
from .state import InvestigationState

logger = logging.getLogger(__name__)


def _route_after_merchant(state: InvestigationState) -> str:
    """MEDIUM depth skips location + KB tools, goes straight to verdict."""
    depth = state.get("investigation_depth", "HIGH")
    if depth == "MEDIUM":
        return "verdict_generation"
    return "location_analysis"


def build_investigation_graph():
    """Build and compile the LangGraph investigation workflow."""
    workflow = StateGraph(InvestigationState)

    # Register nodes
    workflow.add_node("triage", triage_node)
    workflow.add_node("transaction_history", transaction_history_node)
    workflow.add_node("merchant_reputation", merchant_reputation_node)
    workflow.add_node("location_analysis", location_analysis_node)
    workflow.add_node("fraud_pattern_kb", fraud_pattern_kb_node)
    workflow.add_node("verdict_generation", verdict_generation_node)
    workflow.add_node("action", action_node)

    # Edges
    workflow.add_edge(START, "triage")
    workflow.add_edge("triage", "transaction_history")
    workflow.add_edge("transaction_history", "merchant_reputation")

    # Conditional: MEDIUM → verdict, HIGH/CRITICAL → full investigation
    workflow.add_conditional_edges(
        "merchant_reputation",
        _route_after_merchant,
        {
            "location_analysis": "location_analysis",
            "verdict_generation": "verdict_generation",
        },
    )

    workflow.add_edge("location_analysis", "fraud_pattern_kb")
    workflow.add_edge("fraud_pattern_kb", "verdict_generation")
    workflow.add_edge("verdict_generation", "action")
    workflow.add_edge("action", END)

    return workflow.compile()


# Singleton compiled graph
_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_investigation_graph()
    return _compiled_graph


async def run_investigation(
    transaction: dict,
    ml_score: float,
    shap_values: dict,
    db_session=None,
    chromadb_path: str | None = None,
) -> Dict[str, Any]:
    """
    Run the full investigation workflow for a flagged transaction.
    Returns the final investigation state.
    """
    start_ms = time.monotonic()

    graph = get_graph()

    initial_state: InvestigationState = {
        "transaction": transaction,
        "ml_score": ml_score,
        "shap_values": shap_values,
        "investigation_depth": "HIGH",  # overridden by triage node
        "history_analysis": None,
        "merchant_reputation": None,
        "location_feasibility": None,
        "matched_patterns": None,
        "verdict": None,
        "action_taken": None,
        "investigation_duration_ms": 0,
        "db_session": db_session,
        "chromadb_path": chromadb_path,
        "error": None,
    }

    try:
        final_state = await graph.ainvoke(initial_state)
    except Exception as exc:
        logger.error("Investigation failed: %s", exc)
        final_state = {
            **initial_state,
            "error": str(exc),
            "verdict": {
                "risk_level": "HIGH",
                "recommended_action": "REVIEW",
                "confidence": ml_score,
                "risk_factors": ["Investigation error — manual review required"],
                "matched_patterns": [],
                "investigation_summary": f"Automated investigation failed: {exc}. Manual review required.",
            },
            "action_taken": "REVIEW",
        }

    elapsed_ms = int((time.monotonic() - start_ms) * 1000)
    final_state["investigation_duration_ms"] = elapsed_ms

    logger.info("Investigation completed in %d ms", elapsed_ms)
    return final_state
