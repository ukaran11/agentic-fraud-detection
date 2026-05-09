from __future__ import annotations

import logging
import uuid
from typing import Optional

logger = logging.getLogger(__name__)


async def get_merchant_reputation(
    merchant_id: str,
    db_session=None,
) -> dict:
    """
    Fetch merchant fraud reputation from database.
    Falls back to synthetic data when no DB session provided.
    """
    if db_session is None:
        return _mock_merchant(merchant_id)

    from database.repository import get_merchant

    try:
        merchant = await get_merchant(db_session, uuid.UUID(merchant_id))
    except Exception as exc:
        logger.warning("DB error fetching merchant: %s", exc)
        return _mock_merchant(merchant_id)

    if merchant is None:
        return {
            "merchant_id": merchant_id,
            "found": False,
            "fraud_case_count": 0,
            "fraud_rate": 0.0,
            "risk_category": "unknown",
            "risk_score": 0.1,
            "similar_fraud_patterns": [],
        }

    risk_score = _calculate_risk_score(merchant.fraud_case_count, merchant.fraud_rate)

    return {
        "merchant_id": str(merchant.merchant_id),
        "name": merchant.name,
        "category": merchant.category,
        "found": True,
        "fraud_case_count": merchant.fraud_case_count,
        "fraud_rate": round(merchant.fraud_rate, 4),
        "risk_category": merchant.risk_category.value,
        "risk_score": round(risk_score, 3),
        "similar_fraud_patterns": _get_similar_patterns(merchant.category, merchant.fraud_rate),
    }


def _calculate_risk_score(fraud_cases: int, fraud_rate: float) -> float:
    """Composite risk score 0-1 from case count and rate."""
    case_score = min(fraud_cases / 100.0, 1.0)
    return min((case_score * 0.5) + (fraud_rate * 0.5), 1.0)


def _get_similar_patterns(category: str, fraud_rate: float) -> list[str]:
    patterns_map = {
        "electronics": ["CARD_SKIM_001", "CARD_SKIM_002", "LATE_NIGHT_HIGH_001"],
        "grocery": ["VELOCITY_001", "REFUND_FRAUD_001", "LOYALTY_FRAUD_001"],
        "restaurant": ["CARD_SKIM_004", "MERCHANT_COLLUSION_001"],
        "travel": ["TRAVEL_FRAUD_001", "GEO_IMPOSSIBLE_001"],
        "online": ["ACCT_TAKEOVER_001", "PHISHING_001", "CARD_SKIM_006"],
    }
    base = patterns_map.get(category, [])
    if fraud_rate > 0.1:
        base.append("MERCHANT_COLLUSION_001")
    return base[:3]


def _mock_merchant(merchant_id: str) -> dict:
    return {
        "merchant_id": merchant_id,
        "name": "TechStore NYC",
        "category": "electronics",
        "found": True,
        "fraud_case_count": 47,
        "fraud_rate": 0.082,
        "risk_category": "medium",
        "risk_score": 0.41,
        "similar_fraud_patterns": ["CARD_SKIM_001", "LATE_NIGHT_HIGH_001"],
    }
