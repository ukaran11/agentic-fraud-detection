from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

# ──────────────────────────────────────────────────
# Event loop
# ──────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop_policy():
    return asyncio.DefaultEventLoopPolicy()


# ──────────────────────────────────────────────────
# Minimal ML model fixture (small, fast training)
# ──────────────────────────────────────────────────


@pytest.fixture(scope="session")
def trained_model():
    """Train a tiny fraud model for tests (1000 samples)."""
    from ml.model import FraudModel
    from ml.synthetic_data import generate_synthetic_dataset
    from sklearn.model_selection import train_test_split

    df = generate_synthetic_dataset(n_samples=2000, random_state=99)
    X = df.drop(columns=["is_fraud"])
    y = df["is_fraud"]
    X_train, _, y_train, _ = train_test_split(X, y, test_size=0.2, random_state=99)

    model = FraudModel(threshold=0.5)
    model.build()
    model.fit(X_train, y_train)
    return model


@pytest.fixture(scope="session")
def sample_fraud_transaction():
    """A transaction that should be high-risk."""
    return {
        "transaction_id": str(uuid.uuid4()),
        "user_id": str(uuid.uuid4()),
        "merchant_id": str(uuid.uuid4()),
        "transaction_amount": 4500.0,
        "amount": 4500.0,
        "merchant_category": "electronics",
        "hour_of_day": 2,
        "day_of_week": 6,
        "user_avg_transaction": 120.0,
        "user_max_transaction": 300.0,
        "merchant_fraud_rate": 0.18,
        "location_match": 0,
        "time_since_last_transaction": 10.0,
        "transaction_velocity_1hr": 6,
        "is_international": 1,
        "card_present": 0,
        "merchant_latitude": 40.7128,
        "merchant_longitude": -74.0060,
        "user_last_latitude": 19.0760,
        "user_last_longitude": 72.8777,
    }


@pytest.fixture(scope="session")
def sample_legit_transaction():
    """A transaction that should be low-risk."""
    return {
        "transaction_id": str(uuid.uuid4()),
        "user_id": str(uuid.uuid4()),
        "merchant_id": str(uuid.uuid4()),
        "transaction_amount": 45.0,
        "amount": 45.0,
        "merchant_category": "grocery",
        "hour_of_day": 14,
        "day_of_week": 2,
        "user_avg_transaction": 50.0,
        "user_max_transaction": 200.0,
        "merchant_fraud_rate": 0.005,
        "location_match": 1,
        "time_since_last_transaction": 1440.0,
        "transaction_velocity_1hr": 1,
        "is_international": 0,
        "card_present": 1,
        "merchant_latitude": None,
        "merchant_longitude": None,
        "user_last_latitude": None,
        "user_last_longitude": None,
    }


# ──────────────────────────────────────────────────
# ChromaDB in-memory fixture
# ──────────────────────────────────────────────────


@pytest.fixture(scope="session")
def chroma_collection():
    """Build a ChromaDB in-memory collection for tests."""
    from knowledge_base.builder import build_knowledge_base

    collection = build_knowledge_base(persist_directory=None)
    return collection


# ──────────────────────────────────────────────────
# FastAPI test client
# ──────────────────────────────────────────────────


@pytest.fixture
def mock_ml_service(trained_model):
    return trained_model


@pytest.fixture
async def test_client(mock_ml_service):
    """AsyncClient for FastAPI tests with mocked ML service and no real DB."""
    from httpx import ASGITransport, AsyncClient
    from main import create_app
    from api.routes import set_ml_service

    # Patch DB init so it doesn't try to connect
    with patch("database.init_db"), \
         patch("database.get_db_session") as mock_db_dep:
        # Return a mock session
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(scalar_one=lambda: 1))

        async def _fake_db():
            yield mock_session

        mock_db_dep.side_effect = _fake_db

        app = create_app()
        set_ml_service(mock_ml_service)

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield client
