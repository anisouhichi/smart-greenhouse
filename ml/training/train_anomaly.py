"""Unsupervised IsolationForest training for greenhouse sensor anomaly detection."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

from ml.synthetic.generator import generate_diurnal_dataset

MODELS_DIR = Path(__file__).resolve().parents[1] / "models"

ANOMALY_FEATURE_COLUMNS = [
    "temperature",
    "air_humidity",
    "soil_humidity",
    "light_intensity",
    "temp_delta_1",
]


def extract_anomaly_matrix(rows: List[Dict[str, Any]]) -> np.ndarray:
    """Build multivariate sensor vector matrix with 1-step temperature gradient."""
    vectors = []
    for i in range(1, len(rows)):
        cur = rows[i]
        prev = rows[i - 1]
        vectors.append(
            [
                float(cur["temperature"]),
                float(cur["air_humidity"]),
                float(cur["soil_humidity"]),
                float(cur["light_intensity"]),
                float(cur["temperature"]) - float(prev["temperature"]),
            ]
        )
    return np.array(vectors, dtype=float)


def train_and_export(days: int = 30, output_dir: Path = MODELS_DIR) -> Dict[str, Any]:
    """Train IsolationForest on nominal diurnal readings and persist model + provenance."""
    rows = generate_diurnal_dataset(days=days, interval_minutes=5, seed=42)
    X = extract_anomaly_matrix(rows)

    detector = IsolationForest(contamination=0.02, random_state=42, n_estimators=100)
    detector.fit(X)

    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(detector, output_dir / "anomaly_detector.joblib")

    meta_path = output_dir / "metadata.json"
    metadata: Dict[str, Any] = {}
    if meta_path.is_file():
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))

    metadata["anomaly_model"] = {
        "algorithm": "IsolationForest",
        "contamination": 0.02,
        "features": ANOMALY_FEATURE_COLUMNS,
        "trained_on": "synthetic",
        "is_synthetic": True,
        "sample_count": len(X),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata["anomaly_model"]


if __name__ == "__main__":
    summary = train_and_export()
    print(json.dumps(summary, indent=2))
