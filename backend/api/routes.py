from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.schemas import (
    AnalysisResult,
    AnalyticsSummary,
    HealthResponse,
    InvestigationQueueItem,
    PaginatedTransactions,
    ResolveInvestigationRequest,
    TransactionDetail,
    TransactionInput,
    VerdictResponse,
)
from config import settings
from database import get_db_session
from database.models import TransactionStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"/api/{settings.api_version}")

# Module-level references to ML service and app start time
# Populated by main.py on startup
_ml_service = None
_start_time: float = time.monotonic()


def set_ml_service(service) -> None:
    global _ml_service
    _ml_service = service


def get_ml_service():
    return _ml_service


# ──────────────────────────────────────────────────
# POST /transaction/analyze
# ──────────────────────────────────────────────────


@router.post("/transaction/analyze", response_model=AnalysisResult)
async def analyze_transaction(
    body: TransactionInput,
    db: AsyncSession = Depends(get_db_session),
):
    """ML classify + AI investigate a single transaction."""
    ml_service = get_ml_service()
    if ml_service is None or not ml_service.is_loaded:
        raise HTTPException(503, "ML model not loaded")

    tx_dict = _transaction_input_to_features(body)

    # ML prediction
    prediction = ml_service.predict_single(tx_dict)

    # Persist transaction
    from database.repository import (
        create_transaction,
        update_transaction_ml_score,
    )

    tx_id = uuid.uuid4()
    tx_record = {
        "transaction_id": tx_id,
        "user_id": uuid.UUID(body.user_id),
        "merchant_id": uuid.UUID(body.merchant_id),
        "amount": body.amount,
        "currency": body.currency,
        "merchant_category": body.merchant_category,
        "transaction_timestamp": body.transaction_timestamp,
        "merchant_latitude": body.merchant_latitude,
        "merchant_longitude": body.merchant_longitude,
        "card_present": body.card_present,
        "is_international": body.is_international,
        "status": TransactionStatus.pending,
        "ml_fraud_score": prediction.fraud_probability,
    }

    try:
        saved_tx = await create_transaction(db, tx_record)
    except Exception as exc:
        logger.warning("Failed to save transaction to DB: %s", exc)
        saved_tx = None

    # Run agent investigation if score exceeds threshold
    investigation_report = None
    risk_level = None
    recommended_action = None
    confidence = None
    risk_factors = None
    action_taken = None
    duration_ms = None

    if prediction.fraud_probability >= settings.fraud_score_threshold:
        from agent.graph import run_investigation

        tx_for_agent = {**tx_dict, "transaction_id": str(tx_id)}
        final_state = await run_investigation(
            transaction=tx_for_agent,
            ml_score=prediction.fraud_probability,
            shap_values=prediction.feature_contributions,
            db_session=db,
            chromadb_path=settings.chromadb_path,
        )

        verdict = final_state.get("verdict") or {}
        action_taken = final_state.get("action_taken")
        duration_ms = final_state.get("investigation_duration_ms", 0)

        risk_level = verdict.get("risk_level")
        recommended_action = verdict.get("recommended_action")
        confidence = verdict.get("confidence")
        risk_factors = verdict.get("risk_factors", [])

        investigation_report = VerdictResponse(
            risk_level=verdict.get("risk_level", "UNKNOWN"),
            recommended_action=verdict.get("recommended_action", "REVIEW"),
            confidence=verdict.get("confidence", 0.0),
            risk_factors=verdict.get("risk_factors", []),
            matched_patterns=verdict.get("matched_patterns", []),
            investigation_summary=verdict.get("investigation_summary", ""),
        )

        # Persist investigation
        if saved_tx is not None:
            from database.repository import create_investigation

            inv_data = {
                "transaction_id": tx_id,
                "ml_score": prediction.fraud_probability,
                "risk_level": risk_level or "UNKNOWN",
                "recommended_action": recommended_action or "REVIEW",
                "action_taken": action_taken,
                "confidence": confidence or 0.0,
                "risk_factors": risk_factors,
                "matched_patterns": verdict.get("matched_patterns", []),
                "investigation_report": verdict.get("investigation_summary", ""),
                "investigation_duration_ms": duration_ms,
            }
            try:
                await create_investigation(db, inv_data)
            except Exception as exc:
                logger.warning("Failed to save investigation: %s", exc)

    return AnalysisResult(
        transaction_id=str(tx_id),
        ml_score=prediction.fraud_probability,
        is_fraud=prediction.is_fraud,
        shap_values=prediction.feature_contributions,
        investigation_report=investigation_report,
        risk_level=risk_level,
        recommended_action=recommended_action,
        confidence=confidence,
        risk_factors=risk_factors,
        action_taken=action_taken,
        investigation_duration_ms=duration_ms,
    )


# ──────────────────────────────────────────────────
# POST /transaction/batch
# ──────────────────────────────────────────────────


@router.post("/transaction/batch", response_model=List[AnalysisResult])
async def batch_analyze(
    body: List[TransactionInput],
    db: AsyncSession = Depends(get_db_session),
):
    if len(body) > 100:
        raise HTTPException(400, "Batch size cannot exceed 100 transactions")

    results = []
    for tx in body:
        try:
            result = await analyze_transaction(tx, db)
            results.append(result)
        except Exception as exc:
            logger.error("Batch item failed: %s", exc)
            results.append(
                AnalysisResult(
                    transaction_id=str(uuid.uuid4()),
                    ml_score=0.0,
                    is_fraud=False,
                    shap_values={},
                    investigation_report=None,
                    risk_level=None,
                    recommended_action=None,
                    confidence=None,
                    risk_factors=None,
                    action_taken=None,
                    investigation_duration_ms=None,
                )
            )
    return results


# ──────────────────────────────────────────────────
# GET /transaction/{transaction_id}
# ──────────────────────────────────────────────────


@router.get("/transaction/{transaction_id}", response_model=TransactionDetail)
async def get_transaction(
    transaction_id: str,
    db: AsyncSession = Depends(get_db_session),
):
    from database.repository import get_transaction as _get_transaction

    try:
        tx = await _get_transaction(db, uuid.UUID(transaction_id))
    except ValueError:
        raise HTTPException(400, "Invalid transaction_id format")

    if tx is None:
        raise HTTPException(404, "Transaction not found")

    investigation = None
    if tx.investigation:
        investigation = VerdictResponse(
            risk_level=tx.investigation.risk_level,
            recommended_action=tx.investigation.recommended_action,
            confidence=tx.investigation.confidence,
            risk_factors=tx.investigation.risk_factors or [],
            matched_patterns=tx.investigation.matched_patterns or [],
            investigation_summary=tx.investigation.investigation_report or "",
        )

    return TransactionDetail(
        transaction_id=str(tx.transaction_id),
        user_id=str(tx.user_id),
        merchant_id=str(tx.merchant_id),
        amount=float(tx.amount),
        currency=tx.currency,
        merchant_category=tx.merchant_category,
        transaction_timestamp=tx.transaction_timestamp,
        status=tx.status.value,
        ml_fraud_score=tx.ml_fraud_score,
        investigation=investigation,
        created_at=tx.created_at,
    )


# ──────────────────────────────────────────────────
# GET /user/{user_id}/transactions
# ──────────────────────────────────────────────────


@router.get("/user/{user_id}/transactions", response_model=PaginatedTransactions)
async def get_user_transactions(
    user_id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db_session),
):
    from database.repository import get_user_transactions as _get_user_txs

    try:
        uid = uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(400, "Invalid user_id format")

    txs, total = await _get_user_txs(
        db, uid, limit=limit, offset=offset,
        status=status, date_from=date_from, date_to=date_to,
    )

    items = [
        TransactionDetail(
            transaction_id=str(tx.transaction_id),
            user_id=str(tx.user_id),
            merchant_id=str(tx.merchant_id),
            amount=float(tx.amount),
            currency=tx.currency,
            merchant_category=tx.merchant_category,
            transaction_timestamp=tx.transaction_timestamp,
            status=tx.status.value,
            ml_fraud_score=tx.ml_fraud_score,
            investigation=None,
            created_at=tx.created_at,
        )
        for tx in txs
    ]

    return PaginatedTransactions(items=items, total=total, limit=limit, offset=offset)


# ──────────────────────────────────────────────────
# GET /analytics/summary
# ──────────────────────────────────────────────────


@router.get("/analytics/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(db: AsyncSession = Depends(get_db_session)):
    from database.repository import get_analytics_summary

    summary = await get_analytics_summary(db)

    # Hourly volume placeholder (requires a time-series query)
    hourly_volume = [{"hour": h, "count": 0} for h in range(24)]

    return AnalyticsSummary(
        total_transactions_today=summary["total_transactions_today"],
        flagged_count=summary["flagged_count"],
        blocked_count=summary["blocked_count"],
        fraud_rate_percent=summary["fraud_rate_percent"],
        top_risk_merchants=summary["top_risk_merchants"],
        hourly_transaction_volume=hourly_volume,
        avg_investigation_time_ms=summary["avg_investigation_time_ms"],
    )


# ──────────────────────────────────────────────────
# GET /investigations/queue
# ──────────────────────────────────────────────────


@router.get("/investigations/queue", response_model=List[InvestigationQueueItem])
async def get_investigation_queue(db: AsyncSession = Depends(get_db_session)):
    from database.repository import get_review_queue

    txs = await get_review_queue(db)
    items = []
    for tx in txs:
        items.append(
            InvestigationQueueItem(
                transaction_id=str(tx.transaction_id),
                user_id=str(tx.user_id),
                merchant_id=str(tx.merchant_id),
                amount=float(tx.amount),
                merchant_category=tx.merchant_category,
                transaction_timestamp=tx.transaction_timestamp,
                ml_fraud_score=tx.ml_fraud_score,
                risk_level=tx.investigation.risk_level if tx.investigation else None,
                investigation_id=(
                    str(tx.investigation.investigation_id) if tx.investigation else None
                ),
            )
        )
    return items


# ──────────────────────────────────────────────────
# PATCH /investigation/{investigation_id}/resolve
# ──────────────────────────────────────────────────


@router.patch("/investigation/{investigation_id}/resolve")
async def resolve_investigation(
    investigation_id: str,
    body: ResolveInvestigationRequest,
    db: AsyncSession = Depends(get_db_session),
):
    from database.repository import get_investigation, update_investigation
    from database.repository import update_transaction_status

    try:
        inv_uuid = uuid.UUID(investigation_id)
    except ValueError:
        raise HTTPException(400, "Invalid investigation_id format")

    inv = await get_investigation(db, inv_uuid)
    if inv is None:
        raise HTTPException(404, "Investigation not found")

    updated = await update_investigation(
        db, inv_uuid, action_taken=body.action, analyst_notes=body.analyst_notes
    )

    # Update transaction status
    status_map = {
        "APPROVE": TransactionStatus.approved,
        "BLOCK": TransactionStatus.blocked,
    }
    await update_transaction_status(
        db, inv.transaction_id, status_map[body.action]
    )

    return {"investigation_id": investigation_id, "action_taken": body.action}


# ──────────────────────────────────────────────────
# GET /health
# ──────────────────────────────────────────────────


@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db_session)):
    import chromadb

    ml_loaded = _ml_service is not None and _ml_service.is_loaded

    # DB check
    db_connected = False
    try:
        await db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db_connected = True
    except Exception:
        pass

    # ChromaDB check
    chroma_connected = False
    try:
        client = chromadb.PersistentClient(path=settings.chromadb_path)
        client.list_collections()
        chroma_connected = True
    except Exception:
        try:
            client = chromadb.EphemeralClient()
            chroma_connected = True
        except Exception:
            pass

    overall_status = "ok" if (ml_loaded and db_connected) else "degraded"

    return HealthResponse(
        status=overall_status,
        ml_model_loaded=ml_loaded,
        db_connected=db_connected,
        chromadb_connected=chroma_connected,
        version="1.0.0",
        uptime_seconds=round(time.monotonic() - _start_time, 1),
    )


# ──────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────


def _transaction_input_to_features(body: TransactionInput) -> dict:
    """Convert API input to ML feature dict."""
    now = datetime.now(timezone.utc)
    ts = body.transaction_timestamp
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    time_since_last = body.time_since_last_transaction or 60.0

    return {
        "transaction_id": None,
        "user_id": body.user_id,
        "merchant_id": body.merchant_id,
        "amount": body.amount,
        "transaction_amount": body.amount,
        "merchant_category": body.merchant_category,
        "hour_of_day": ts.hour,
        "day_of_week": ts.weekday(),
        "user_avg_transaction": body.user_avg_transaction or 150.0,
        "user_max_transaction": body.user_max_transaction or 500.0,
        "merchant_fraud_rate": body.merchant_fraud_rate or 0.02,
        "location_match": int(body.location_match if body.location_match is not None else True),
        "time_since_last_transaction": time_since_last,
        "transaction_velocity_1hr": body.transaction_velocity_1hr or 1,
        "is_international": int(body.is_international),
        "card_present": int(body.card_present),
        # Pass through geo for agent
        "merchant_latitude": body.merchant_latitude,
        "merchant_longitude": body.merchant_longitude,
        "user_last_latitude": body.user_last_latitude,
        "user_last_longitude": body.user_last_longitude,
    }
