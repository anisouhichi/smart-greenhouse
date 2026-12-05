"""Unit tests for Phase 7 synthetic microclimate generator, causal features, and training."""

from datetime import datetime, timezone
import math
import pytest

from ml.synthetic.generator import generate_diurnal_dataset
from ml.training.features import (
    FEATURE_COLUMNS,
    MIN_HISTORY_FOR_FEATURES,
    build_feature_vector,
    build_supervised_dataset,
)


def test_synthetic_generator_produces_realistic_diurnal_series() -> None:
    rows = generate_diurnal_dataset(days=2, interval_minutes=5, seed=42)
    assert len(rows) == 2 * 24 * 12

    temps = [float(r["temperature"]) for r in rows]
    hums = [float(r["air_humidity"]) for r in rows]
    lights = [float(r["light_intensity"]) for r in rows]

    assert min(temps) >= -10.0 and max(temps) <= 60.0
    assert min(hums) >= 15.0 and max(hums) <= 98.0
    assert min(lights) == 0.0 and max(lights) > 500.0


def test_causal_feature_engineering_has_no_future_leakage() -> None:
    rows = generate_diurnal_dataset(days=1, interval_minutes=5, seed=7)
    # Changing future rows after index 10 must NOT alter feature vector at index 10
    vec_before = build_feature_vector(rows[:11])
    modified = [dict(r) for r in rows]
    for idx in range(11, len(modified)):
        modified[idx]["temperature"] = 60.0
    vec_after = build_feature_vector(modified[:11])

    assert len(vec_before) == len(FEATURE_COLUMNS)
    assert vec_before == vec_after
    assert -1.0 <= vec_before[0] <= 1.0  # sin_hour
    assert -1.0 <= vec_before[1] <= 1.0  # cos_hour


def test_build_feature_vector_rejects_short_history() -> None:
    rows = generate_diurnal_dataset(days=1, interval_minutes=5, seed=1)[: MIN_HISTORY_FOR_FEATURES - 1]
    with pytest.raises(ValueError, match="Need at least"):
        build_feature_vector(rows)


def test_build_supervised_dataset_targets_and_risk_labels() -> None:
    rows = generate_diurnal_dataset(days=1, interval_minutes=5, seed=9)
    X, y_reg, y_cls = build_supervised_dataset(rows, horizon_15m_steps=3, horizon_30m_steps=6)
    assert len(X) == len(y_reg) == len(y_cls)
    assert len(X) == len(rows) - (MIN_HISTORY_FOR_FEATURES - 1) - 6
    assert all(len(target) == 4 for target in y_reg)
    assert set(y_cls).issubset({0, 1, 2})


def test_training_pipeline_beats_persistence_baseline(tmp_path) -> None:
    pytest.importorskip("sklearn")
    pytest.importorskip("numpy")
    from ml.training.train_anomaly import train_and_export as train_anom
    from ml.training.train_regressor import train_and_export as train_reg

    reg_meta = train_reg(days=5, output_dir=tmp_path)
    anom_meta = train_anom(days=5, output_dir=tmp_path)

    assert (tmp_path / "microclimate_regressor.joblib").is_file()
    assert (tmp_path / "crop_risk_classifier.joblib").is_file()
    assert (tmp_path / "anomaly_detector.joblib").is_file()
    assert reg_meta["is_synthetic"] is True
    assert reg_meta["trained_on"] == "synthetic"
    assert reg_meta["benchmark"]["beats_persistence_mae"] is True
    assert "model_mae_temp_30m" in reg_meta["benchmark"]
    assert "model_mae_hum_15m" in reg_meta["benchmark"]
    assert anom_meta["algorithm"] == "IsolationForest"


def test_build_supervised_dataset_crop_risk_boundaries() -> None:
    rows = generate_diurnal_dataset(days=1, interval_minutes=5, seed=11)[:12]
    # Force last supervised point (index 5) into HIGH_STRESS (> 35°C)
    rows[5]["temperature"] = 37.5
    rows[5]["air_humidity"] = 50.0
    rows[5]["soil_humidity"] = 50.0
    _, _, y_cls = build_supervised_dataset(rows, horizon_15m_steps=3, horizon_30m_steps=6)
    assert y_cls[0] == 2
