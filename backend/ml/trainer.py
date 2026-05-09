from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.model_selection import train_test_split

from .evaluator import evaluate_model
from .model import FraudModel
from .preprocessor import ALL_FEATURES, CATEGORICAL_FEATURES, prepare_features
from .synthetic_data import generate_synthetic_dataset

logger = logging.getLogger(__name__)


def train_pipeline(
    n_samples: int = 100_000,
    model_output_path: str = "./ml/models/fraud_model.joblib",
    random_state: int = 42,
) -> FraudModel:
    """
    Full training pipeline:
    1. Generate synthetic data
    2. Feature engineering + SMOTE
    3. Train XGBoost via FraudModel pipeline
    4. Evaluate metrics
    5. Save model
    """
    logger.info("Generating %d synthetic transactions...", n_samples)
    df = generate_synthetic_dataset(n_samples=n_samples, random_state=random_state)

    X = df.drop(columns=["is_fraud"])
    y = df["is_fraud"]

    logger.info("Fraud rate: %.2f%%", y.mean() * 100)

    # Train/val/test split: 70/15/15
    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y, test_size=0.30, random_state=random_state, stratify=y
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.50, random_state=random_state, stratify=y_temp
    )

    logger.info(
        "Split sizes — train: %d, val: %d, test: %d",
        len(X_train), len(X_val), len(X_test),
    )

    # Feature engineering
    X_train_fe = prepare_features(X_train)
    X_test_fe = prepare_features(X_test)

    # SMOTE on one-hot encoded train set
    X_train_enc = pd.get_dummies(X_train_fe, columns=CATEGORICAL_FEATURES)
    smote = SMOTE(random_state=random_state, k_neighbors=5)
    X_resampled, y_resampled = smote.fit_resample(X_train_enc, y_train)
    logger.info(
        "After SMOTE — class distribution: %s",
        dict(zip(*np.unique(y_resampled, return_counts=True))),
    )

    # Train the serving model on original (non-SMOTE) train data using the
    # FraudModel internal ColumnTransformer pipeline.
    logger.info("Training serving model pipeline...")
    model = FraudModel(threshold=0.5)
    model.build()
    model.fit(X_train, y_train)

    # Evaluate on held-out test set
    metrics = evaluate_model(model, X_test, y_test)
    logger.info("Test metrics: %s", metrics)

    # Warn if below targets (synthetic data may vary)
    for metric, threshold, name in [
        (metrics["precision"], 0.70, "Precision"),
        (metrics["recall"], 0.65, "Recall"),
        (metrics["auc_roc"], 0.90, "AUC-ROC"),
    ]:
        if metric < threshold:
            logger.warning("%s %.3f below target %.3f", name, metric, threshold)

    logger.info("Saving model to %s", model_output_path)
    Path(model_output_path).parent.mkdir(parents=True, exist_ok=True)
    model.save(model_output_path)
    logger.info("Training complete.")

    return model
