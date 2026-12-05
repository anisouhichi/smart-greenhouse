"""Chronological TimeSeriesSplit training for microclimate forecasting & crop risk classification."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import TimeSeriesSplit

from ml.synthetic.generator import generate_diurnal_dataset
from ml.training.features import FEATURE_COLUMNS, build_supervised_dataset

MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
MODEL_VERSION = "rf_microclimate_v1.2.0"


def evaluate_against_persistence(
    X: np.ndarray,
    y_reg: np.ndarray,
    n_splits: int = 5,
) -> Dict[str, Any]:
    """Run strict chronological TimeSeriesSplit evaluation vs persistence baseline (y_t = y_{t-1})."""
    tscv = TimeSeriesSplit(n_splits=n_splits)
    model_maes: List[float] = []
    model_rmses: List[float] = []
    model_r2s: List[float] = []
    model_temp30_maes: List[float] = []
    model_hum15_maes: List[float] = []
    baseline_maes: List[float] = []
    baseline_rmses: List[float] = []
    baseline_temp30_maes: List[float] = []
    baseline_hum15_maes: List[float] = []

    temp_idx = FEATURE_COLUMNS.index("temperature")
    hum_idx = FEATURE_COLUMNS.index("air_humidity")

    for train_idx, test_idx in tscv.split(X):
        reg = RandomForestRegressor(n_estimators=80, max_depth=14, random_state=42, n_jobs=-1)
        reg.fit(X[train_idx], y_reg[train_idx])
        preds = reg.predict(X[test_idx])
        y_true = y_reg[test_idx]

        # Persistence baseline predicts current t values for +15m and +30m horizons
        cur_t = X[test_idx, temp_idx]
        cur_h = X[test_idx, hum_idx]
        baseline = np.column_stack([cur_t, cur_t, cur_h, cur_h])

        model_maes.append(float(mean_absolute_error(y_true[:, 0], preds[:, 0])))
        model_rmses.append(float(np.sqrt(mean_squared_error(y_true[:, 0], preds[:, 0]))))
        model_r2s.append(float(r2_score(y_true[:, 0], preds[:, 0])))
        model_temp30_maes.append(float(mean_absolute_error(y_true[:, 1], preds[:, 1])))
        model_hum15_maes.append(float(mean_absolute_error(y_true[:, 2], preds[:, 2])))

        baseline_maes.append(float(mean_absolute_error(y_true[:, 0], baseline[:, 0])))
        baseline_rmses.append(float(np.sqrt(mean_squared_error(y_true[:, 0], baseline[:, 0]))))
        baseline_temp30_maes.append(float(mean_absolute_error(y_true[:, 1], baseline[:, 1])))
        baseline_hum15_maes.append(float(mean_absolute_error(y_true[:, 2], baseline[:, 2])))

    return {
        "cv_strategy": f"TimeSeriesSplit(n_splits={n_splits})",
        "model_mae_temp_15m": round(float(np.mean(model_maes)), 4),
        "model_rmse_temp_15m": round(float(np.mean(model_rmses)), 4),
        "model_r2_temp_15m": round(float(np.mean(model_r2s)), 4),
        "model_mae_temp_30m": round(float(np.mean(model_temp30_maes)), 4),
        "model_mae_hum_15m": round(float(np.mean(model_hum15_maes)), 4),
        "persistence_mae_temp_15m": round(float(np.mean(baseline_maes)), 4),
        "persistence_rmse_temp_15m": round(float(np.mean(baseline_rmses)), 4),
        "persistence_mae_temp_30m": round(float(np.mean(baseline_temp30_maes)), 4),
        "persistence_mae_hum_15m": round(float(np.mean(baseline_hum15_maes)), 4),
        "beats_persistence_mae": bool(np.mean(model_maes) < np.mean(baseline_maes)),
    }


def train_and_export(days: int = 30, output_dir: Path = MODELS_DIR) -> Dict[str, Any]:
    """Generate synthetic diurnal dataset, benchmark, train final models, and persist artifacts."""
    rows = generate_diurnal_dataset(days=days, interval_minutes=5, seed=42)
    X_list, y_reg_list, y_cls_list = build_supervised_dataset(rows)
    X = np.array(X_list, dtype=float)
    y_reg = np.array(y_reg_list, dtype=float)
    y_cls = np.array(y_cls_list, dtype=int)

    benchmark = evaluate_against_persistence(X, y_reg, n_splits=5)

    regressor = RandomForestRegressor(n_estimators=100, max_depth=16, random_state=42, n_jobs=-1)
    regressor.fit(X, y_reg)

    classifier = RandomForestClassifier(n_estimators=80, max_depth=12, random_state=42, n_jobs=-1)
    classifier.fit(X, y_cls)

    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(regressor, output_dir / "microclimate_regressor.joblib")
    joblib.dump(classifier, output_dir / "crop_risk_classifier.joblib")

    metadata: Dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "trained_on": "synthetic",
        "is_synthetic": True,
        "sample_count": len(rows),
        "feature_columns": FEATURE_COLUMNS,
        "crop_risk_labels": {
            "0": "OPTIMAL",
            "1": "MODERATE_STRESS",
            "2": "HIGH_STRESS",
        },
        "benchmark": benchmark,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    meta_path = output_dir / "metadata.json"
    if meta_path.is_file():
        existing = json.loads(meta_path.read_text(encoding="utf-8"))
        existing.update(metadata)
        metadata = existing
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    summary = train_and_export()
    print(json.dumps(summary, indent=2))
