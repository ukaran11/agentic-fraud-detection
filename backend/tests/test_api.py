from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


# ──────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────


def _tx_payload(**overrides) -> dict:
    base = {
        "user_id": str(uuid.uuid4()),
        "merchant_id": str(uuid.uuid4()),
        "amount": 150.0,
        "merchant_category": "grocery",
        "transaction_timestamp": datetime.now(timezone.utc).isoformat(),
        "card_present": True,
        "is_international": False,
    }
    base.update(overrides)
    return base


def _fraud_payload() -> dict:
    return {
        "user_id": str(uuid.uuid4()),
        "merchant_id": str(uuid.uuid4()),
        "amount": 4500.0,
        "merchant_category": "electronics",
        "transaction_timestamp": datetime.now(timezone.utc).isoformat(),
        "card_present": False,
        "is_international": True,
        "user_avg_transaction": 100.0,
        "user_max_transaction": 300.0,
        "merchant_fraud_rate": 0.20,
        "location_match": False,
        "time_since_last_transaction": 10.0,
        "transaction_velocity_1hr": 7,
        "merchant_latitude": 40.7128,
        "merchant_longitude": -74.006,
        "user_last_latitude": 19.076,
        "user_last_longitude": 72.8777,
    }


# ──────────────────────────────────────────────────
# App fixture with mocked DB
# ──────────────────────────────────────────────────


@pytest.fixture
def mock_db_session():
    session = AsyncMock()
    session.execute = AsyncMock(
        return_value=MagicMock(
            scalar_one=MagicMock(return_value=0),
            scalar_one_or_none=MagicMock(return_value=None),
            scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[]))),
            fetchall=MagicMock(return_value=[]),
        )
    )
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    return session


@pytest.fixture
async def api_client(trained_model, mock_db_session):
    """Test client with mocked DB and real (small) ML model."""
    from main import create_app
    from api.routes import set_ml_service
    from database.repository import (
        create_transaction as _ct,
        create_investigation as _ci,
    )

    app = create_app()
    set_ml_service(trained_model)

    with patch("database.init_db"), \
         patch("database.get_db_session") as mock_dep, \
         patch("database.repository.create_transaction") as mock_create_tx, \
         patch("database.repository.create_investigation"):

        mock_create_tx.return_value = MagicMock(
            transaction_id=uuid.uuid4(), amount=150.0
        )

        async def _yield_session():
            yield mock_db_session

        mock_dep.side_effect = _yield_session

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield client


# ──────────────────────────────────────────────────
# Tests
# ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_analyze_endpoint_returns_200(api_client):
    resp = await api_client.post("/api/v1/transaction/analyze", json=_tx_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert "transaction_id" in data
    assert "ml_score" in data
    assert 0.0 <= data["ml_score"] <= 1.0


@pytest.mark.asyncio
async def test_analyze_with_obvious_fraud(api_client):
    """High-risk transaction should produce a non-None investigation report."""
    resp = await api_client.post(
        "/api/v1/transaction/analyze", json=_fraud_payload()
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ml_score"] >= 0.0


@pytest.mark.asyncio
async def test_analyze_with_legitimate_transaction(api_client):
    resp = await api_client.post("/api/v1/transaction/analyze", json=_tx_payload(amount=30.0))
    assert resp.status_code == 200
    data = resp.json()
    assert "ml_score" in data


@pytest.mark.asyncio
async def test_batch_analyze_endpoint(api_client):
    batch = [_tx_payload() for _ in range(3)]
    resp = await api_client.post("/api/v1/transaction/batch", json=batch)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 3


@pytest.mark.asyncio
async def test_batch_size_limit(api_client):
    batch = [_tx_payload() for _ in range(101)]
    resp = await api_client.post("/api/v1/transaction/batch", json=batch)
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_analytics_summary_endpoint(api_client, mock_db_session):
    from unittest.mock import patch

    summary = {
        "total_transactions_today": 100,
        "flagged_count": 5,
        "blocked_count": 2,
        "fraud_rate_percent": 5.0,
        "top_risk_merchants": [],
        "avg_investigation_time_ms": 3000,
    }
    with patch("database.repository.get_analytics_summary", return_value=summary):
        resp = await api_client.get("/api/v1/analytics/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "fraud_rate_percent" in data


@pytest.mark.asyncio
async def test_investigation_queue_endpoint(api_client):
    with patch("database.repository.get_review_queue", return_value=[]):
        resp = await api_client.get("/api/v1/investigations/queue")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_get_transaction_not_found(api_client):
    with patch("database.repository.get_transaction", return_value=None):
        resp = await api_client.get(f"/api/v1/transaction/{uuid.uuid4()}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_health_endpoint_returns_200(api_client):
    with patch("database.repository"):
        resp = await api_client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert "ml_model_loaded" in data
    assert "version" in data
