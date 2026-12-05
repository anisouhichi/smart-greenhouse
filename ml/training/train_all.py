"""Unified CLI entrypoint to train and export all Phase 7 ML artifacts."""

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from ml.training.train_anomaly import train_and_export as train_anomaly
from ml.training.train_regressor import MODELS_DIR, train_and_export as train_regressor


def train_all(days: int = 30, output_dir: Path = MODELS_DIR) -> Dict[str, Any]:
    """Train microclimate regressor, crop risk classifier, and anomaly detector."""
    reg_meta = train_regressor(days=days, output_dir=output_dir)
    anom_meta = train_anomaly(days=days, output_dir=output_dir)
    return {"regressor": reg_meta, "anomaly": anom_meta}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train Smart Greenhouse ML models.")
    parser.add_argument("--days", type=int, default=30, help="Days of synthetic diurnal telemetry to generate.")
    parser.add_argument("--output-dir", type=Path, default=MODELS_DIR, help="Directory for serialized artifacts.")
    args = parser.parse_args()

    result = train_all(days=args.days, output_dir=args.output_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
