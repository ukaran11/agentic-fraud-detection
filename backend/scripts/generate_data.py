#!/usr/bin/env python
"""Generate synthetic training dataset and save to CSV."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

# Allow running from scripts/ directory
sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    from ml.synthetic_data import generate_synthetic_dataset

    output_dir = Path("ml/data")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "fraud_dataset.csv"

    logger.info("Generating 100,000 synthetic transactions...")
    df = generate_synthetic_dataset(n_samples=100_000)

    df.to_csv(output_path, index=False)
    logger.info("Dataset saved to %s", output_path)
    logger.info("Shape: %s | Fraud rate: %.2f%%", df.shape, df["is_fraud"].mean() * 100)


if __name__ == "__main__":
    main()
