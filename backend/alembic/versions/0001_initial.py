"""Initial schema

Revision ID: 0001_initial
Revises: 
Create Date: 2025-01-01 00:00:00
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("risk_score", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("is_blocked", sa.Boolean, nullable=False, server_default="false"),
    )

    op.create_table(
        "merchants",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("risk_category", sa.String(20), nullable=False, server_default="low"),
        sa.Column("fraud_case_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_transaction_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "transactions",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("merchant_id", sa.UUID(as_uuid=True), sa.ForeignKey("merchants.id"), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("ml_fraud_score", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("raw_features", postgresql.JSONB, nullable=True),
    )

    op.create_table(
        "investigations",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("transaction_id", sa.UUID(as_uuid=True), sa.ForeignKey("transactions.id"), nullable=False),
        sa.Column("risk_level", sa.String(10), nullable=False),
        sa.Column("verdict_summary", sa.Text, nullable=False),
        sa.Column("action_taken", sa.String(10), nullable=False),
        sa.Column("risk_factors", postgresql.JSONB, nullable=False),
        sa.Column("matched_patterns", postgresql.JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.UUID(as_uuid=True), nullable=True),
    )

    # Indexes
    op.create_index("ix_transactions_user_id", "transactions", ["user_id"])
    op.create_index("ix_transactions_merchant_id", "transactions", ["merchant_id"])
    op.create_index("ix_transactions_status", "transactions", ["status"])
    op.create_index("ix_transactions_created_at", "transactions", ["created_at"])
    op.create_index("ix_investigations_transaction_id", "investigations", ["transaction_id"])
    op.create_index("ix_investigations_resolved_at", "investigations", ["resolved_at"])


def downgrade() -> None:
    op.drop_table("investigations")
    op.drop_table("transactions")
    op.drop_table("merchants")
    op.drop_table("users")
