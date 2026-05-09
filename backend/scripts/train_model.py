#!/usr/bin/env python
"""Train XGBoost fraud detection model and save to disk."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    from ml.trainer import train_pipeline

    model_path = "ml/models/fraud_model.joblib"
    logger.info("Starting model training...")
    model = train_pipeline(
        n_samples=100_000,
        model_output_path=model_path,
    )
    logger.info("Model saved to %s", model_path)
    logger.info("Model loaded: %s", model.is_loaded)


if __name__ == "__main__":
    main()
