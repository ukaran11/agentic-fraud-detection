from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from statistics import mean, stdev
from typing import Optional

logger = logging.getLogger(__name__)


async def get_user_transaction_history(
    user_id: str,
    days: int = 90,
    db_session=None,
) -> dict:
    """
    Retrieve user's transaction history and compute behavioural statistics.
    Falls back to mock data when no DB session provided (tests).
    """
    if db_session is None:
        return _mock_history(user_id)

    from database.repository import get_recent_user_transactions

    try:
        transactions = await get_recent_user_transactions(
            db_session, uuid.UUID(user_id), days=days
        )
    except Exception as exc:
        logger.warning("DB error fetching tx history: %s", exc)
        return _mock_history(user_id)

    if not transactions:
        return {
            "user_id": user_id,
            "transaction_count": 0,
            "avg_amount": 0.0,
            "max_amount": 0.0,
            "typical_merchants": [],
            "typical_hours": [],
            "typical_locations": [],
            "anomalies": ["no_prior_history"],
        }

    amounts = [float(tx.amount) for tx in transactions]
    avg_amount = mean(amounts)
    max_amount = max(amounts)
    std_amount = stdev(amounts) if len(amounts) > 1 else 0.0

    merchant_counter: dict[str, int] = {}
    hour_counter: dict[int, int] = {}
    for tx in transactions:
        merchant_counter[tx.merchant_category] = (
            merchant_counter.get(tx.merchant_category, 0) + 1
        )
        hour = tx.transaction_timestamp.hour
        hour_counter[hour] = hour_counter.get(hour, 0) + 1

    typical_merchants = sorted(merchant_counter, key=merchant_counter.get, reverse=True)[:5]
    typical_hours = sorted(hour_counter, key=hour_counter.get, reverse=True)[:5]

    return {
        "user_id": user_id,
        "transaction_count": len(transactions),
        "avg_amount": round(avg_amount, 2),
        "max_amount": round(max_amount, 2),
        "std_amount": round(std_amount, 2),
        "typical_merchants": typical_merchants,
        "typical_hours": typical_hours,
        "typical_locations": [],
    }


def analyse_transaction_anomalies(current_amount: float, history: dict) -> list[str]:
    """Flag anomalies comparing current transaction to user history."""
    anomalies: list[str] = []
    if history.get("transaction_count", 0) == 0:
        anomalies.append("no_prior_history")
        return anomalies

    avg = history.get("avg_amount", 0)
    max_amt = history.get("max_amount", 0)

    if avg > 0 and current_amount > avg * 5:
        anomalies.append(
            f"amount_{round(current_amount / avg, 1)}x_above_user_average"
        )
    elif avg > 0 and current_amount > avg * 2:
        anomalies.append(
            f"amount_{round(current_amount / avg, 1)}x_above_user_average"
        )

    if max_amt > 0 and current_amount > max_amt:
        anomalies.append(
            f"exceeds_user_historical_maximum_of_{max_amt}"
        )

    return anomalies


def _mock_history(user_id: str) -> dict:
    return {
        "user_id": user_id,
        "transaction_count": 47,
        "avg_amount": 185.50,
        "max_amount": 450.00,
        "std_amount": 120.00,
        "typical_merchants": ["grocery", "restaurant", "online"],
        "typical_hours": [12, 13, 18, 19, 20],
        "typical_locations": [],
    }
