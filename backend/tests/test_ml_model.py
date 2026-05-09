from __future__ import annotations

import pickle
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml.evaluator import evaluate_model
from ml.model import FraudModel
from ml.preprocessor import prepare_features
from ml.synthetic_data import generate_synthetic_dataset


@pytest.fixture(scope="module")
def dataset():
    return generate_synthetic_dataset(n_samples=5000, random_state=7)


@pytest.fixture(scope="module")
def model_and_splits(dataset):
    from sklearn.model_selection import train_test_split

    X = dataset.drop(columns=["is_fraud"])
    y = dataset["is_fraud"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=7, stratify=y
    )
    model = FraudModel(threshold=0.5)
    model.build()
    model.fit(X_train, y_train)
    return model, X_test, y_test


def test_model_trains_successfully(model_and_splits):
    model, _, _ = model_and_splits
    assert model.is_loaded


def test_model_precision_above_threshold(model_and_splits):
    model, X_test, y_test = model_and_splits
    metrics = evaluate_model(model, X_test, y_test)
    assert metrics["precision"] >= 0.50, f"Precision {metrics['precision']:.3f} too low"


def test_model_recall_above_threshold(model_and_splits):
    model, X_test, y_test = model_and_splits
    metrics = evaluate_model(model, X_test, y_test)
    assert metrics["recall"] >= 0.40, f"Recall {metrics['recall']:.3f} too low"


def test_model_auc_above_threshold(model_and_splits):
    model, X_test, y_test = model_and_splits
    metrics = evaluate_model(model, X_test, y_test)
    assert metrics["auc_roc"] >= 0.85, f"AUC-ROC {metrics['auc_roc']:.3f} too low"


def test_model_predicts_known_fraud_correctly(trained_model):
    """High-risk transaction should get high fraud probability."""
    tx = {
        "transaction_amount": 4500.0,
        "merchant_category": "electronics",
        "hour_of_day": 2,
        "day_of_week": 6,
        "user_avg_transaction": 100.0,
        "user_max_transaction": 250.0,
        "merchant_fraud_rate": 0.20,
        "location_match": 0,
        "time_since_last_transaction": 5.0,
        "transaction_velocity_1hr": 7,
        "is_international": 1,
        "card_present": 0,
    }
    result = trained_model.predict_single(tx)
    assert result.fraud_probability > 0.3, (
        f"Expected high fraud prob, got {result.fraud_probability:.3f}"
    )


def test_model_predicts_legitimate_correctly(trained_model):
    """Low-risk transaction should get low fraud probability."""
    tx = {
        "transaction_amount": 35.0,
        "merchant_category": "grocery",
        "hour_of_day": 13,
        "day_of_week": 2,
        "user_avg_transaction": 40.0,
        "user_max_transaction": 120.0,
        "merchant_fraud_rate": 0.003,
        "location_match": 1,
        "time_since_last_transaction": 2000.0,
        "transaction_velocity_1hr": 1,
        "is_international": 0,
        "card_present": 1,
    }
    result = trained_model.predict_single(tx)
    assert result.fraud_probability < 0.7, (
        f"Expected low fraud prob, got {result.fraud_probability:.3f}"
    )


def test_shap_values_returned(trained_model):
    """SHAP contributions dict should be non-empty."""
    tx = {
        "transaction_amount": 200.0,
        "merchant_category": "online",
        "hour_of_day": 10,
        "day_of_week": 1,
        "user_avg_transaction": 150.0,
        "user_max_transaction": 400.0,
        "merchant_fraud_rate": 0.03,
        "location_match": 1,
        "time_since_last_transaction": 300.0,
        "transaction_velocity_1hr": 2,
        "is_international": 0,
        "card_present": 1,
    }
    result = trained_model.predict_single(tx)
    assert isinstance(result.feature_contributions, dict)
    assert len(result.feature_contributions) > 0


def test_model_serialization_and_loading(trained_model, tmp_path):
    """Model saved and re-loaded should produce identical predictions."""
    model_path = str(tmp_path / "test_model.joblib")
    trained_model.save(model_path)

    loaded = FraudModel()
    loaded.load(model_path)

    tx = {
        "transaction_amount": 500.0,
        "merchant_category": "electronics",
        "hour_of_day": 3,
        "day_of_week": 5,
        "user_avg_transaction": 100.0,
        "user_max_transaction": 200.0,
        "merchant_fraud_rate": 0.05,
        "location_match": 0,
        "time_since_last_transaction": 30.0,
        "transaction_velocity_1hr": 3,
        "is_international": 0,
        "card_present": 1,
    }

    orig = trained_model.predict_single(tx)
    reloaded = loaded.predict_single(tx)

    assert abs(orig.fraud_probability - reloaded.fraud_probability) < 1e-6
