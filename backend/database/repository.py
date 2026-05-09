from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import Investigation, Merchant, Transaction, TransactionStatus, User


# ─────────────────────────────────────────
# User queries
# ─────────────────────────────────────────


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> Optional[User]:
    result = await session.execute(select(User).where(User.user_id == user_id))
    return result.scalar_one_or_none()


# ─────────────────────────────────────────
# Transaction queries
# ─────────────────────────────────────────


async def create_transaction(
    session: AsyncSession, data: dict
) -> Transaction:
    tx = Transaction(**data)
    session.add(tx)
    await session.flush()
    await session.refresh(tx)
    return tx


async def get_transaction(
    session: AsyncSession, transaction_id: uuid.UUID
) -> Optional[Transaction]:
    result = await session.execute(
        select(Transaction)
        .where(Transaction.transaction_id == transaction_id)
        .options(
            selectinload(Transaction.user),
            selectinload(Transaction.merchant),
            selectinload(Transaction.investigation),
        )
    )
    return result.scalar_one_or_none()


async def get_user_transactions(
    session: AsyncSession,
    user_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
    status: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> tuple[list[Transaction], int]:
    q = select(Transaction).where(Transaction.user_id == user_id)
    if status:
        q = q.where(Transaction.status == status)
    if date_from:
        q = q.where(Transaction.transaction_timestamp >= date_from)
    if date_to:
        q = q.where(Transaction.transaction_timestamp <= date_to)

    count_q = select(func.count()).select_from(q.subquery())
    total = (await session.execute(count_q)).scalar_one()

    q = q.order_by(Transaction.transaction_timestamp.desc()).limit(limit).offset(offset)
    result = await session.execute(q)
    return result.scalars().all(), total


async def get_recent_user_transactions(
    session: AsyncSession,
    user_id: uuid.UUID,
    days: int = 90,
) -> list[Transaction]:
    from sqlalchemy import func as sqlfunc

    cutoff = datetime.now(timezone.utc)
    from datetime import timedelta

    cutoff = cutoff - timedelta(days=days)
    result = await session.execute(
        select(Transaction)
        .where(Transaction.user_id == user_id)
        .where(Transaction.transaction_timestamp >= cutoff)
        .order_by(Transaction.transaction_timestamp.desc())
        .limit(500)
    )
    return result.scalars().all()


async def update_transaction_status(
    session: AsyncSession, transaction_id: uuid.UUID, status: TransactionStatus
) -> None:
    await session.execute(
        update(Transaction)
        .where(Transaction.transaction_id == transaction_id)
        .values(status=status)
    )


async def update_transaction_ml_score(
    session: AsyncSession, transaction_id: uuid.UUID, ml_score: float
) -> None:
    await session.execute(
        update(Transaction)
        .where(Transaction.transaction_id == transaction_id)
        .values(ml_fraud_score=ml_score)
    )


async def get_transactions_paginated(
    session: AsyncSession,
    limit: int = 20,
    offset: int = 0,
    status: Optional[str] = None,
) -> tuple[list[Transaction], int]:
    q = select(Transaction).options(
        selectinload(Transaction.user),
        selectinload(Transaction.merchant),
    )
    if status:
        q = q.where(Transaction.status == status)

    count_q = select(func.count()).select_from(q.subquery())
    total = (await session.execute(count_q)).scalar_one()

    q = q.order_by(Transaction.created_at.desc()).limit(limit).offset(offset)
    result = await session.execute(q)
    return result.scalars().all(), total


# ─────────────────────────────────────────
# Merchant queries
# ─────────────────────────────────────────


async def get_merchant(
    session: AsyncSession, merchant_id: uuid.UUID
) -> Optional[Merchant]:
    result = await session.execute(
        select(Merchant).where(Merchant.merchant_id == merchant_id)
    )
    return result.scalar_one_or_none()


async def get_merchants_by_category(
    session: AsyncSession, category: str
) -> list[Merchant]:
    result = await session.execute(
        select(Merchant).where(Merchant.category == category)
    )
    return result.scalars().all()


# ─────────────────────────────────────────
# Investigation queries
# ─────────────────────────────────────────


async def create_investigation(
    session: AsyncSession, data: dict
) -> Investigation:
    inv = Investigation(**data)
    session.add(inv)
    await session.flush()
    await session.refresh(inv)
    return inv


async def get_investigation(
    session: AsyncSession, investigation_id: uuid.UUID
) -> Optional[Investigation]:
    result = await session.execute(
        select(Investigation)
        .where(Investigation.investigation_id == investigation_id)
        .options(selectinload(Investigation.transaction))
    )
    return result.scalar_one_or_none()


async def get_review_queue(session: AsyncSession) -> list[Transaction]:
    result = await session.execute(
        select(Transaction)
        .where(Transaction.status == TransactionStatus.under_review)
        .options(
            selectinload(Transaction.investigation),
            selectinload(Transaction.merchant),
            selectinload(Transaction.user),
        )
        .order_by(Transaction.created_at.desc())
    )
    return result.scalars().all()


async def update_investigation(
    session: AsyncSession,
    investigation_id: uuid.UUID,
    action_taken: str,
    analyst_notes: Optional[str] = None,
) -> Optional[Investigation]:
    await session.execute(
        update(Investigation)
        .where(Investigation.investigation_id == investigation_id)
        .values(action_taken=action_taken, analyst_notes=analyst_notes)
    )
    return await get_investigation(session, investigation_id)


# ─────────────────────────────────────────
# Analytics queries
# ─────────────────────────────────────────


async def get_analytics_summary(session: AsyncSession) -> dict:
    from datetime import date, timedelta

    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    # Today's totals
    total_today = (
        await session.execute(
            select(func.count(Transaction.transaction_id)).where(
                Transaction.created_at >= today_start
            )
        )
    ).scalar_one()

    flagged_count = (
        await session.execute(
            select(func.count(Transaction.transaction_id)).where(
                Transaction.ml_fraud_score >= 0.5,
                Transaction.created_at >= today_start,
            )
        )
    ).scalar_one()

    blocked_count = (
        await session.execute(
            select(func.count(Transaction.transaction_id)).where(
                Transaction.status == TransactionStatus.blocked,
                Transaction.created_at >= today_start,
            )
        )
    ).scalar_one()

    fraud_rate = (flagged_count / total_today * 100) if total_today > 0 else 0.0

    # Top risk merchants
    top_merchants_result = await session.execute(
        select(Merchant.name, Merchant.fraud_case_count)
        .order_by(Merchant.fraud_case_count.desc())
        .limit(5)
    )
    top_risk_merchants = [
        {"name": row[0], "fraud_cases": row[1]}
        for row in top_merchants_result.fetchall()
    ]

    # Avg investigation time
    avg_investigation_ms = (
        await session.execute(
            select(func.avg(Investigation.investigation_duration_ms))
        )
    ).scalar_one() or 0

    return {
        "total_transactions_today": total_today,
        "flagged_count": flagged_count,
        "blocked_count": blocked_count,
        "fraud_rate_percent": round(fraud_rate, 2),
        "top_risk_merchants": top_risk_merchants,
        "avg_investigation_time_ms": int(avg_investigation_ms),
    }
