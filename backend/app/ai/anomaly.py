"""Runtime unsupervised IsolationForest sensor anomaly detection."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from backend.app.core.logging import logger
from backend.app.schemas.ai import AnomalyItem

try:
    import joblib
    HAS_JOBLIB = True
except (ImportError, Exception):  # pragma: no cover - environment dependent
    HAS_JOBLIB = False
    joblib = None  # type: ignore[assignment]

DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[3] / "ml" / "models"
MIN_ANOMALY_SAMPLES = 2


class AnomalyDetector:
    """Evaluates recent sensor vectors against a trained IsolationForest artifact."""

    def __init__(self, models_dir: Path = DEFAULT_MODELS_DIR, model: Optional[Any] = None) -> None:
        self._models_dir = models_dir
        self._model: Optional[Any] = model

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True
        model_path = self._models_dir / "anomaly_detector.joblib"
        if not HAS_JOBLIB or not model_path.is_file():
            return False
        try:
            self._model = joblib.load(model_path)
            return True
        except Exception as exc:
            logger.warning("Failed to load anomaly detector artifact: %s", exc)
            return False

    def detect(
        self,
        readings: Sequence[Dict[str, Any]],
    ) -> Tuple[Optional[List[AnomalyItem]], Optional[str]]:
        """Return scored AnomalyItem list or (None, reason) when model/history is unavailable."""
        if not self._ensure_loaded():
            return None, "model_not_trained"

        if len(readings) < MIN_ANOMALY_SAMPLES:
            return None, "insufficient_data"

        vectors = [
            [
                float(readings[i]["temperature"]),
                float(readings[i]["air_humidity"]),
                float(readings[i]["soil_humidity"]),
                float(readings[i]["light_intensity"]),
                float(readings[i]["temperature"]) - float(readings[i - 1]["temperature"]),
            ]
            for i in range(1, len(readings))
        ]

        preds = self._model.predict(vectors)
        scores = self._model.decision_function(vectors)

        items: List[AnomalyItem] = []
        for idx, (pred, score) in enumerate(zip(preds, scores)):
            row = readings[idx + 1]
            is_outlier = int(pred) == -1
            ts = row.get("timestamp") or datetime.now(timezone.utc)
            items.append(
                AnomalyItem(
                    id=f"ANOM_{idx + 1:03d}",
                    timestamp=ts,
                    sensor="MULTIVARIATE_MICROCLIMATE",
                    value=float(row["temperature"]),
                    score=round(float(score), 4),
                    type="OUTLIER" if is_outlier else "INLIER",
                    description=(
                        "Sensor vector deviates from learned diurnal microclimate manifold."
                        if is_outlier
                        else "Microclimate vector is nominal."
                    ),
                )
            )
        return list(reversed(items)), None
