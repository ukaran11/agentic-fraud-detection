from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


# ──────────────────────────────────────────────────
# Request Models
# ──────────────────────────────────────────────────


class TransactionInput(BaseModel):
    user_id: str = Field(..., description="User UUID")
    merchant_id: str = Field(..., description="Merchant UUID")
    amount: float = Field(..., gt=0, description="Transaction amount in USD")
    currency: str = Field(default="USD", max_length=3)
    merchant_category: str = Field(
        ...,
        description="electronics|grocery|restaurant|travel|online",
    )
    transaction_timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="ISO 8601 transaction timestamp",
    )
    merchant_latitude: Optional[float] = None
    merchant_longitude: Optional[float] = None
    user_last_latitude: Optional[float] = None
    user_last_longitude: Optional[float] = None
    card_present: bool = True
    is_international: bool = False

    # Optional pre-computed features (if not provided, derived at inference time)
    user_avg_transaction: Optional[float] = None
    user_max_transaction: Optional[float] = None
    merchant_fraud_rate: Optional[float] = None
    location_match: Optional[bool] = None
    time_since_last_transaction: Optional[float] = None
    transaction_velocity_1hr: Optional[int] = 1


class ResolveInvestigationRequest(BaseModel):
    action: str = Field(..., pattern="^(APPROVE|BLOCK)$")
    analyst_notes: Optional[str] = Field(None, max_length=2000)


# ──────────────────────────────────────────────────
# Response Models
# ──────────────────────────────────────────────────


class VerdictResponse(BaseModel):
    risk_level: str
    recommended_action: str
    confidence: float
    risk_factors: List[str]
    matched_patterns: List[str]
    investigation_summary: str


class AnalysisResult(BaseModel):
    transaction_id: str
    ml_score: float
    is_fraud: bool
    shap_values: Dict[str, float]
    investigation_report: Optional[VerdictResponse]
    risk_level: Optional[str]
    recommended_action: Optional[str]
    confidence: Optional[float]
    risk_factors: Optional[List[str]]
    action_taken: Optional[str]
    investigation_duration_ms: Optional[int]


class TransactionDetail(BaseModel):
    transaction_id: str
    user_id: str
    merchant_id: str
    amount: float
    currency: str
    merchant_category: str
    transaction_timestamp: datetime
    status: str
    ml_fraud_score: Optional[float]
    investigation: Optional[VerdictResponse]
    created_at: datetime


class PaginatedTransactions(BaseModel):
    items: List[TransactionDetail]
    total: int
    limit: int
    offset: int


class AnalyticsSummary(BaseModel):
    total_transactions_today: int
    flagged_count: int
    blocked_count: int
    fraud_rate_percent: float
    top_risk_merchants: List[Dict[str, Any]]
    hourly_transaction_volume: List[Dict[str, Any]]
    avg_investigation_time_ms: int


class InvestigationQueueItem(BaseModel):
    transaction_id: str
    user_id: str
    merchant_id: str
    amount: float
    merchant_category: str
    transaction_timestamp: datetime
    ml_fraud_score: Optional[float]
    risk_level: Optional[str]
    investigation_id: Optional[str]


class HealthResponse(BaseModel):
    status: str
    ml_model_loaded: bool
    db_connected: bool
    chromadb_connected: bool
    version: str
    uptime_seconds: float
