from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from .preprocessor import build_preprocessor, prepare_features


@dataclass
class PredictionResult:
    fraud_probability: float
    is_fraud: bool
    feature_contributions: dict[str, float]
    threshold: float = 0.5


class FraudModel:
    """Wraps XGBoost + preprocessing pipeline with SHAP explainability."""

    def __init__(self, threshold: float = 0.5):
        self.threshold = threshold
        self._pipeline: Optional[Pipeline] = None
        self._explainer: Optional[shap.TreeExplainer] = None
        self._feature_names: list[str] = []

    # ──────────────────────────────────────
    # Build
    # ──────────────────────────────────────

    def build(self) -> None:
        preprocessor = build_preprocessor()
        classifier = XGBClassifier(
            n_estimators=300,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=3,
            gamma=0.1,
            reg_alpha=0.1,
            reg_lambda=1.0,
            scale_pos_weight=10,  # handle class imbalance
            use_label_encoder=False,
            eval_metric="logloss",
            random_state=42,
            n_jobs=-1,
        )
        self._pipeline = Pipeline(
            steps=[("preprocessor", preprocessor), ("classifier", classifier)]
        )

    # ──────────────────────────────────────
    # Fit
    # ──────────────────────────────────────

    def fit(self, X: pd.DataFrame, y: pd.Series) -> None:
        if self._pipeline is None:
            self.build()
        X_prepared = prepare_features(X)
        self._pipeline.fit(X_prepared, y)
        # Build SHAP explainer on transformed data
        X_transformed = self._pipeline.named_steps["preprocessor"].transform(X_prepared)
        self._explainer = shap.TreeExplainer(self._pipeline.named_steps["classifier"])
        self._feature_names = list(
            self._pipeline.named_steps["preprocessor"].get_feature_names_out()
        )

    # ──────────────────────────────────────
    # Predict
    # ──────────────────────────────────────

    def predict_single(self, transaction: dict) -> PredictionResult:
        """Predict fraud for a single transaction dict."""
        if self._pipeline is None:
            raise RuntimeError("Model not loaded. Call fit() or load().")

        df = pd.DataFrame([transaction])
        X = prepare_features(df)
        proba = float(self._pipeline.predict_proba(X)[0, 1])
        is_fraud = proba >= self.threshold

        # SHAP values
        contributions = self._get_shap_contributions(X)

        return PredictionResult(
            fraud_probability=proba,
            is_fraud=is_fraud,
            feature_contributions=contributions,
            threshold=self.threshold,
        )

    def _get_shap_contributions(self, X: pd.DataFrame) -> dict[str, float]:
        if self._explainer is None:
            return {}
        X_transformed = self._pipeline.named_steps["preprocessor"].transform(X)
        shap_values = self._explainer.shap_values(X_transformed)
        # For binary classification shap_values is shape (1, n_features)
        if isinstance(shap_values, list):
            values = shap_values[1][0]
        else:
            values = shap_values[0] if shap_values.ndim > 1 else shap_values

        # Map to top-10 features by absolute contribution
        pairs = sorted(
            zip(self._feature_names, values.tolist()),
            key=lambda x: abs(x[1]),
            reverse=True,
        )[:10]
        return {name: round(float(val), 4) for name, val in pairs}

    # ──────────────────────────────────────
    # Serialisation
    # ──────────────────────────────────────

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = {
            "pipeline": self._pipeline,
            "explainer": self._explainer,
            "feature_names": self._feature_names,
            "threshold": self.threshold,
        }
        joblib.dump(payload, path)

    def load(self, path: str) -> None:
        payload = joblib.load(path)
        self._pipeline = payload["pipeline"]
        self._explainer = payload["explainer"]
        self._feature_names = payload["feature_names"]
        self.threshold = payload["threshold"]

    @property
    def is_loaded(self) -> bool:
        return self._pipeline is not None
