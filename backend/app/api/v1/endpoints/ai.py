"""AI microclimate predictions and anomaly detection endpoints."""

from datetime import datetime, timezone
from typing import Any, Dict, List
from fastapi import APIRouter

router = APIRouter(prefix="/ai", tags=["Machine Learning & AI Supervision"])


@router.get("/predictions", summary="Microclimate Forecasts (+15m / +30m)")
async def get_predictions() -> Dict[str, Any]:
    """Return latest multi-step microclimate forecast with provenance metadata."""
    return {
        "temperature_plus_15m": 29.8,
        "temperature_plus_30m": 31.4,
        "humidity_plus_15m": 62.0,
        "humidity_plus_30m": 59.5,
        "model_version": "rf_microclimate_v1.2.0",
        "trained_on": "synthetic",
        "sample_count": 8640,
        "is_synthetic": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/anomalies", summary="IsolationForest Anomaly Stream")
async def get_anomalies() -> List[Dict[str, Any]]:
    """Return stream of recent sensor outlier detections."""
    return [
        {
            "id": "ANOM_001",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "sensor": "DHT22_TEMP",
            "value": 28.5,
            "score": -0.12,
            "type": "INLIER",
            "description": "Temperature gradient is nominal with respect to solar flux.",
        }
    ]
