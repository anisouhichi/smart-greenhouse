"""AI microclimate predictions and anomaly detection endpoints."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from backend.app.ai.anomaly import AnomalyDetector, MIN_ANOMALY_SAMPLES
from backend.app.ai.predictor import MicroclimatePredictor
from backend.app.schemas.ai import AnomalyItem, PredictionsPayload
from backend.app.services.greenhouse_service import GreenhouseService, get_greenhouse_service
from ml.training.features import MIN_HISTORY_FOR_FEATURES

router = APIRouter(prefix="/ai", tags=["Machine Learning & AI Supervision"])

_predictor_instance: Optional[MicroclimatePredictor] = None
_detector_instance: Optional[AnomalyDetector] = None


def get_predictor() -> MicroclimatePredictor:
    global _predictor_instance
    if _predictor_instance is None:
        _predictor_instance = MicroclimatePredictor()
    return _predictor_instance


def set_predictor(predictor: Optional[MicroclimatePredictor]) -> None:
    global _predictor_instance
    _predictor_instance = predictor


def get_detector() -> AnomalyDetector:
    global _detector_instance
    if _detector_instance is None:
        _detector_instance = AnomalyDetector()
    return _detector_instance


def set_detector(detector: Optional[AnomalyDetector]) -> None:
    global _detector_instance
    _detector_instance = detector


@router.get(
    "/predictions",
    response_model=PredictionsPayload,
    summary="Microclimate Forecasts (+15m / +30m)",
)
async def get_predictions(
    service: GreenhouseService = Depends(get_greenhouse_service),
    predictor: MicroclimatePredictor = Depends(get_predictor),
) -> Any:
    """Return latest multi-step microclimate forecast with provenance, or 503 if unavailable."""
    readings = service.repository.get_readings(service.twin.state.greenhouse_id, limit=24)
    prediction, reason = predictor.predict(readings)
    if prediction is None:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "insufficient_data",
                "reason": reason,
                "required_samples": MIN_HISTORY_FOR_FEATURES,
                "available_samples": len(readings),
            },
        )

    service.twin.set_predictions(prediction)
    service.repository.save_prediction(
        service.twin.state.greenhouse_id,
        prediction.model_dump(mode="json"),
    )
    return prediction


@router.get(
    "/anomalies",
    response_model=List[AnomalyItem],
    summary="IsolationForest Anomaly Stream",
)
async def get_anomalies(
    service: GreenhouseService = Depends(get_greenhouse_service),
    detector: AnomalyDetector = Depends(get_detector),
) -> Any:
    """Return scored anomaly stream, or 503 if model/history is unavailable."""
    readings = service.repository.get_readings(service.twin.state.greenhouse_id, limit=24)
    items, reason = detector.detect(readings)
    if items is None:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "insufficient_data",
                "reason": reason,
                "required_samples": MIN_ANOMALY_SAMPLES,
                "available_samples": len(readings),
            },
        )
    return items
