from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TransactionStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    blocked = "blocked"
    under_review = "under_review"


class MerchantRiskCategory(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    home_latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    home_longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    transactions: Mapped[list["Transaction"]] = relationship(
        "Transaction", back_populates="user", lazy="select"
    )


class Merchant(Base):
    __tablename__ = "merchants"

    merchant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fraud_case_count: Mapped[int] = mapped_column(Integer, default=0)
    fraud_rate: Mapped[float] = mapped_column(Float, default=0.0)
    risk_category: Mapped[MerchantRiskCategory] = mapped_column(
        Enum(MerchantRiskCategory), default=MerchantRiskCategory.low
    )

    transactions: Mapped[list["Transaction"]] = relationship(
        "Transaction", back_populates="merchant", lazy="select"
    )


class Transaction(Base):
    __tablename__ = "transactions"

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("merchants.merchant_id"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    merchant_category: Mapped[str] = mapped_column(String(100), nullable=False)
    transaction_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    merchant_latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    merchant_longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    card_present: Mapped[bool] = mapped_column(Boolean, default=True)
    is_international: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[TransactionStatus] = mapped_column(
        Enum(TransactionStatus), default=TransactionStatus.pending
    )
    ml_fraud_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship("User", back_populates="transactions")
    merchant: Mapped["Merchant"] = relationship(
        "Merchant", back_populates="transactions"
    )
    investigation: Mapped[Optional["Investigation"]] = relationship(
        "Investigation", back_populates="transaction", uselist=False
    )


class Investigation(Base):
    __tablename__ = "investigations"

    investigation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transactions.transaction_id"),
        nullable=False,
        unique=True,
    )
    ml_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    recommended_action: Mapped[str] = mapped_column(String(20), nullable=False)
    action_taken: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    risk_factors: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    matched_patterns: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    investigation_report: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    investigation_duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    analyst_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    transaction: Mapped["Transaction"] = relationship(
        "Transaction", back_populates="investigation"
    )
