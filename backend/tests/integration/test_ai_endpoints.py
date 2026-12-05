"""Integration tests for Phase 7 AI predictions & anomalies endpoints."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi.testclient import TestClient

from backend.app.ai.anomaly import AnomalyDetector
from backend.app.ai.predictor import MicroclimatePredictor
from backend.app.api.v1.endpoints.ai import set_detector, set_predictor
from backend.app.database.mock_adapter import InMemoryRepository
from backend.app.database.mongo import set_repository
from backend.app.services.greenhouse_service import reset_greenhouse_service
from backend.app.services.transport_service import HttpTransport, set_device_transport


class _StubRegressor:
    def predict(self, X):
        return [[30.1, 31.2, 61.5, 59.0]]


class _StubClassifier:
    def predict(self, X):
        return [1]


class _StubIsolationForest:
    def predict(self, X):
        return [1 for _ in X]

    def decision_function(self, X):
        return [0.14 for _ in X]


def test_missing_models_return_503_insufficient_data(client: TestClient, tmp_path: Path) -> None:
    set_predictor(MicroclimatePredictor(models_dir=tmp_path))
    set_detector(AnomalyDetector(models_dir=tmp_path))
    set_repository(InMemoryRepository())
    set_device_transport(HttpTransport())
    reset_greenhouse_service(None)
    try:
        pred_res = client.get("/api/v1/ai/predictions")
        assert pred_res.status_code == 503
        assert pred_res.json()["status"] == "insufficient_data"

        anom_res = client.get("/api/v1/ai/anomalies")
        assert anom_res.status_code == 503
        assert anom_res.json()["status"] == "insufficient_data"
    finally:
        set_predictor(None)
        set_detector(None)
        set_repository(None)
        set_device_transport(None)
        reset_greenhouse_service(None)


def test_predictions_and_anomalies_return_provenance_when_ready(client: TestClient) -> None:
    repo = InMemoryRepository()
    repo.connect()
    set_repository(repo)
    set_device_transport(HttpTransport())
    set_predictor(
        MicroclimatePredictor(
            model=_StubRegressor(),
            classifier=_StubClassifier(),
            metadata={
                "model_version": "rf_microclimate_v1.2.0",
                "trained_on": "synthetic",
                "sample_count": 8640,
                "is_synthetic": True,
                "crop_risk_labels": {"0": "OPTIMAL", "1": "MODERATE_STRESS", "2": "HIGH_STRESS"},
                "benchmark": {
                    "cv_strategy": "TimeSeriesSplit(n_splits=5)",
                    "model_mae_temp_15m": 0.38,
                    "persistence_mae_temp_15m": 0.82,
                    "beats_persistence_mae": True,
                },
            },
        )
    )
    set_detector(AnomalyDetector(model=_StubIsolationForest()))
    reset_greenhouse_service(None)
    try:
        t0 = datetime(2026, 12, 5, 11, 30, 0, tzinfo=timezone.utc)
        for i in range(6):
            client.post(
                "/api/v1/sensors/data",
                json={
                    "greenhouse_id": "GH_001",
                    "temperature": 28.0 + i * 0.2,
                    "air_humidity": 64.0 - i * 0.3,
                    "soil_humidity": 55.0,
                    "light_intensity": 800.0,
                    "ventilation_angle": 0,
                    "timestamp": (t0 + timedelta(minutes=5 * i)).isoformat(),
                },
            )

        pred_res = client.get("/api/v1/ai/predictions")
        assert pred_res.status_code == 200
        pred = pred_res.json()
        assert pred["temperature_plus_15m"] == 30.1
        assert pred["crop_risk"] == "MODERATE_STRESS"
        assert pred["trained_on"] == "synthetic"
        assert pred["is_synthetic"] is True
        assert pred["sample_count"] == 8640
        assert pred["benchmark"]["beats_persistence_mae"] is True

        anom_res = client.get("/api/v1/ai/anomalies")
        assert anom_res.status_code == 200
        anoms = anom_res.json()
        assert len(anoms) == 5
        assert anoms[0]["type"] == "INLIER"
    finally:
        set_predictor(None)
        set_detector(None)
        set_repository(None)
        set_device_transport(None)
        reset_greenhouse_service(None)
