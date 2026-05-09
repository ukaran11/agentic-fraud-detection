from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)


async def query_fraud_kb(
    transaction_description: str,
    persist_directory: Optional[str] = None,
    n_results: int = 3,
) -> list[dict]:
    """
    RAG query over ChromaDB fraud pattern knowledge base.
    Returns top matching fraud patterns with similarity scores.
    """
    try:
        from knowledge_base.retriever import FraudPatternRetriever

        retriever = FraudPatternRetriever(persist_directory=persist_directory)
        results = retriever.query(transaction_description, n_results=n_results)
        return results
    except Exception as exc:
        logger.warning("ChromaDB query failed: %s", exc)
        return []


def build_transaction_description(transaction: dict, shap_values: dict) -> str:
    """
    Build a natural-language description of a transaction for KB querying.
    """
    parts = [
        f"Transaction of ${transaction.get('amount', 0):.2f}",
        f"at {transaction.get('merchant_category', 'unknown')} merchant",
    ]

    hour = transaction.get("hour_of_day")
    if hour is not None:
        if 0 <= hour <= 5:
            parts.append("during late night hours")
        elif 6 <= hour <= 11:
            parts.append("during morning hours")
        elif 12 <= hour <= 17:
            parts.append("during afternoon hours")
        else:
            parts.append("during evening hours")

    if not transaction.get("location_match", True):
        parts.append("with location mismatch")

    if transaction.get("is_international", False):
        parts.append("international transaction")

    if not transaction.get("card_present", True):
        parts.append("card not present")

    velocity = transaction.get("transaction_velocity_1hr", 1)
    if velocity >= 4:
        parts.append(f"high velocity ({velocity} transactions in 1 hour)")

    # Add top SHAP features as context
    top_shap = sorted(shap_values.items(), key=lambda x: abs(x[1]), reverse=True)[:3]
    if top_shap:
        shap_context = ", ".join(
            f"{k}={v:+.3f}" for k, v in top_shap
        )
        parts.append(f"key risk features: {shap_context}")

    return ". ".join(parts) + "."
