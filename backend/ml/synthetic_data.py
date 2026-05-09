from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd


MERCHANT_CATEGORIES = ["electronics", "grocery", "restaurant", "travel", "online"]


def generate_synthetic_dataset(n_samples: int = 100_000, random_state: int = 42) -> pd.DataFrame:
    """Generate synthetic fraud detection dataset with ~2% fraud rate."""
    rng = np.random.default_rng(random_state)
    random.seed(random_state)

    # Base transaction amounts — log-normal distribution
    transaction_amount = rng.lognormal(mean=4.5, sigma=1.2, size=n_samples).clip(1, 50_000)

    merchant_category = rng.choice(MERCHANT_CATEGORIES, size=n_samples)
    hour_of_day = rng.integers(0, 24, size=n_samples)
    day_of_week = rng.integers(0, 7, size=n_samples)

    # User history profiles
    user_avg_transaction = rng.lognormal(mean=4.2, sigma=0.8, size=n_samples).clip(5, 2_000)
    user_max_transaction = user_avg_transaction * rng.uniform(2.0, 8.0, size=n_samples)

    merchant_fraud_rate = rng.beta(a=0.5, b=10, size=n_samples).clip(0, 1)
    location_match = rng.choice([True, False], p=[0.85, 0.15], size=n_samples)
    time_since_last_transaction = rng.exponential(scale=240, size=n_samples).clip(1, 10_080)
    transaction_velocity_1hr = rng.integers(1, 10, size=n_samples)
    is_international = rng.choice([True, False], p=[0.12, 0.88], size=n_samples)
    card_present = rng.choice([True, False], p=[0.75, 0.25], size=n_samples)

    # ── Fraud label construction ──────────────────────────────────────────────
    # Fraud probability driven by risk factors
    fraud_score = np.zeros(n_samples)

    # High amount relative to user average
    amount_ratio = transaction_amount / user_avg_transaction
    fraud_score += np.where(amount_ratio > 5, 0.35, np.where(amount_ratio > 2, 0.15, 0))

    # High-risk merchant
    fraud_score += np.where(merchant_fraud_rate > 0.15, 0.25, np.where(merchant_fraud_rate > 0.08, 0.10, 0))

    # Location mismatch
    fraud_score += np.where(~location_match, 0.20, 0)

    # Late night
    fraud_score += np.where((hour_of_day >= 0) & (hour_of_day <= 4), 0.15, 0)

    # High velocity
    fraud_score += np.where(transaction_velocity_1hr >= 5, 0.15, 0)

    # International card-not-present
    fraud_score += np.where(is_international & ~card_present, 0.20, 0)

    # Electronics at night
    fraud_score += np.where(
        (merchant_category == "electronics") & ((hour_of_day >= 0) & (hour_of_day <= 4)),
        0.15,
        0,
    )

    # Normalise + add noise
    fraud_score = (fraud_score + rng.uniform(0, 0.05, size=n_samples)).clip(0, 1)

    # Target ~2% fraud rate via threshold
    threshold = np.percentile(fraud_score, 98)
    is_fraud = (fraud_score >= threshold).astype(int)

    df = pd.DataFrame(
        {
            "transaction_amount": transaction_amount,
            "merchant_category": merchant_category,
            "hour_of_day": hour_of_day,
            "day_of_week": day_of_week,
            "user_avg_transaction": user_avg_transaction,
            "user_max_transaction": user_max_transaction,
            "merchant_fraud_rate": merchant_fraud_rate,
            "location_match": location_match.astype(int),
            "time_since_last_transaction": time_since_last_transaction,
            "transaction_velocity_1hr": transaction_velocity_1hr,
            "is_international": is_international.astype(int),
            "card_present": card_present.astype(int),
            "is_fraud": is_fraud,
        }
    )

    return df


if __name__ == "__main__":
    df = generate_synthetic_dataset()
    print(f"Dataset shape: {df.shape}")
    print(f"Fraud rate: {df['is_fraud'].mean():.2%}")
    print(df.describe())
