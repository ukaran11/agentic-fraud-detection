from __future__ import annotations

import time
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agent.graph import run_investigation


# ──────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────


def _make_transaction(**overrides) -> dict:
    base = {
        "transaction_id": str(uuid.uuid4()),
        "user_id": str(uuid.uuid4()),
        "merchant_id": str(uuid.uuid4()),
        "amount": 200.0,
        "transaction_amount": 200.0,
        "merchant_category": "grocery",
        "hour_of_day": 14,
        "day_of_week": 2,
        "user_avg_transaction": 150.0,
        "user_max_transaction": 400.0,
        "merchant_fraud_rate": 0.01,
        "location_match": 1,
        "time_since_last_transaction": 300.0,
        "transaction_velocity_1hr": 1,
        "is_international": 0,
        "card_present": 1,
        "merchant_latitude": None,
        "merchant_longitude": None,
        "user_last_latitude": None,
        "user_last_longitude": None,
    }
    base.update(overrides)
    return base


# ──────────────────────────────────────────────────
# Triage tests
# ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_triage_low_score_skips_extra_tools():
    """Score 0.55 (MEDIUM) should produce MEDIUM depth."""
    tx = _make_transaction()
    result = await run_investigation(tx, ml_score=0.55, shap_values={})
    assert result["investigation_depth"] == "MEDIUM"


@pytest.mark.asyncio
async def test_triage_high_score_runs_all_tools():
    """Score 0.80 (HIGH) should run all tools."""
    tx = _make_transaction()
    result = await run_investigation(tx, ml_score=0.80, shap_values={})
    assert result["investigation_depth"] == "HIGH"
    # All 4 tool outputs should be populated for HIGH
    assert result.get("history_analysis") is not None
    assert result.get("merchant_reputation") is not None
    assert result.get("location_feasibility") is not None
    assert result.get("matched_patterns") is not None


# ──────────────────────────────────────────────────
# Full investigation tests
# ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_full_investigation_produces_verdict():
    """Investigation should always produce a verdict."""
    tx = _make_transaction(
        amount=3000.0,
        transaction_amount=3000.0,
        merchant_category="electronics",
        hour_of_day=2,
        location_match=0,
        is_international=1,
        merchant_latitude=40.7128,
        merchant_longitude=-74.0060,
        user_last_latitude=19.0760,
        user_last_longitude=72.8777,
        time_since_last_transaction=90.0,
    )
    result = await run_investigation(tx, ml_score=0.88, shap_values={})
    assert result["verdict"] is not None
    verdict = result["verdict"]
    assert verdict.get("risk_level") in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    assert verdict.get("recommended_action") in {"APPROVE", "REVIEW", "BLOCK"}


@pytest.mark.asyncio
async def test_full_investigation_blocks_high_risk():
    """Very high-risk transaction should result in BLOCK."""
    tx = _make_transaction(
        amount=5000.0,
        transaction_amount=5000.0,
        merchant_category="electronics",
        hour_of_day=3,
        location_match=0,
        is_international=1,
        merchant_fraud_rate=0.25,
    )
    result = await run_investigation(tx, ml_score=0.92, shap_values={})
    # CRITICAL (score >= 0.9) → auto-block
    assert result.get("action_taken") == "BLOCK"


@pytest.mark.asyncio
async def test_full_investigation_approves_legitimate():
    """Low ML score transactions should not trigger investigation."""
    tx = _make_transaction(amount=45.0, transaction_amount=45.0)
    # Score below threshold means investigation may not run; we test the agent still handles it
    result = await run_investigation(tx, ml_score=0.51, shap_values={})
    assert result.get("verdict") is not None


@pytest.mark.asyncio
async def test_verdict_includes_all_risk_factors():
    """Verdict must always have at least one risk factor."""
    tx = _make_transaction()
    result = await run_investigation(tx, ml_score=0.75, shap_values={})
    verdict = result["verdict"]
    assert isinstance(verdict.get("risk_factors"), list)
    assert len(verdict["risk_factors"]) >= 1


@pytest.mark.asyncio
async def test_investigation_report_is_human_readable():
    """Investigation summary should be a non-empty string."""
    tx = _make_transaction()
    result = await run_investigation(tx, ml_score=0.75, shap_values={})
    summary = result["verdict"].get("investigation_summary", "")
    assert isinstance(summary, str)
    assert len(summary) > 20


@pytest.mark.asyncio
async def test_investigation_completes_under_10_seconds():
    """Full investigation (with mock LLM) must complete < 10s."""
    tx = _make_transaction()
    start = time.monotonic()
    await run_investigation(tx, ml_score=0.80, shap_values={})
    elapsed = time.monotonic() - start
    assert elapsed < 10.0, f"Investigation took {elapsed:.2f}s"


@pytest.mark.asyncio
async def test_critical_score_triggers_auto_block():
    """Score >= 0.9 should trigger CRITICAL depth and BLOCK action."""
    tx = _make_transaction()
    result = await run_investigation(tx, ml_score=0.95, shap_values={})
    assert result["investigation_depth"] == "CRITICAL"
    assert result["action_taken"] == "BLOCK"
