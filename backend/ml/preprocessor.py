from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


NUMERIC_FEATURES = [
    "transaction_amount",
    "hour_of_day",
    "day_of_week",
    "user_avg_transaction",
    "user_max_transaction",
    "merchant_fraud_rate",
    "time_since_last_transaction",
    "transaction_velocity_1hr",
    # Engineered
    "amount_to_avg_ratio",
    "amount_to_max_ratio",
]

CATEGORICAL_FEATURES = ["merchant_category"]

BOOLEAN_FEATURES = [
    "location_match",
    "is_international",
    "card_present",
    "is_late_night",
    "is_high_risk_merchant",
]

ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES + BOOLEAN_FEATURES


def add_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add derived features inplace and return the dataframe."""
    df = df.copy()
    df["amount_to_avg_ratio"] = df["transaction_amount"] / (df["user_avg_transaction"] + 1e-9)
    df["amount_to_max_ratio"] = df["transaction_amount"] / (df["user_max_transaction"] + 1e-9)
    df["is_late_night"] = df["hour_of_day"].isin([0, 1, 2, 3, 4, 5]).astype(int)
    df["is_high_risk_merchant"] = (df["merchant_fraud_rate"] > 0.1).astype(int)
    return df


def build_preprocessor() -> ColumnTransformer:
    numeric_transformer = Pipeline(
        steps=[("scaler", StandardScaler())]
    )
    categorical_transformer = Pipeline(
        steps=[("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]
    )
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES + BOOLEAN_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )
    return preprocessor


def prepare_features(df: pd.DataFrame) -> pd.DataFrame:
    """Apply feature engineering and return df with model-ready columns."""
    df = add_engineered_features(df)
    return df[ALL_FEATURES].copy()
