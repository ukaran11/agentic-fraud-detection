from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

if TYPE_CHECKING:
    from .model import FraudModel


def evaluate_model(model: "FraudModel", X_test: pd.DataFrame, y_test: pd.Series) -> dict:
    """Evaluate model on test set and return metrics dict."""
    from .preprocessor import prepare_features

    X_test_fe = prepare_features(X_test)
    y_proba = model._pipeline.predict_proba(X_test_fe)[:, 1]
    y_pred = (y_proba >= model.threshold).astype(int)

    precision = precision_score(y_test, y_pred, zero_division=0)
    recall = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    auc_roc = roc_auc_score(y_test, y_proba)

    metrics = {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "auc_roc": round(auc_roc, 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "classification_report": classification_report(
            y_test, y_pred, output_dict=True
        ),
    }

    return metrics
