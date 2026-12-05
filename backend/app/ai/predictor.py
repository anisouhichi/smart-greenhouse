"""Runtime microclimate forecast inference using trained RandomForest artifacts."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

from backend.app.core.logging import logger
from backend.app.schemas.ai import PredictionsPayload
from ml.training.features import MIN_HISTORY_FOR_FEATURES, build_feature_vector

try:
    import joblib
    HAS_JOBLIB = True
except (ImportError, Exception):  # pragma: no cover - environment dependent
    HAS_JOBLIB = False
    joblib = None  # type: ignore[assignment]

DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[3] / "ml" / "models"
DEFAULT_RISK_LABELS: Dict[str, str] = {
    "0": "OPTIMAL",
    "1": "MODERATE_STRESS",
    "2": "HIGH_STRESS",
}


class MicroclimatePredictor:
    """Loads serialized regressor, crop-risk classifier, and metadata without fabricating predictions."""

    def __init__(
        self,
        models_dir: Path = DEFAULT_MODELS_DIR,
        model: Optional[Any] = None,
        metadata: Optional[Dict[str, Any]] = None,
        classifier: Optional[Any] = None,
    ) -> None:
        self._models_dir = models_dir
        self._model: Optional[Any] = model
        self._metadata: Optional[Dict[str, Any]] = metadata
        self._classifier: Optional[Any] = classifier

    def _ensure_loaded(self) -> bool:
        if self._model is not None and self._metadata is not None:
            return True
        model_path = self._models_dir / "microclimate_regressor.joblib"
        classifier_path = self._models_dir / "crop_risk_classifier.joblib"
        meta_path = self._models_dir / "metadata.json"
        if not HAS_JOBLIB or not model_path.is_file() or not meta_path.is_file():
            return False
        try:
            self._model = joblib.load(model_path)
            self._metadata = json.loads(meta_path.read_text(encoding="utf-8"))
            if self._classifier is None and classifier_path.is_file():
                self._classifier = joblib.load(classifier_path)
            return True
        except Exception as exc:
            logger.warning("Failed to load ML predictor artifacts: %s", exc)
            return False

    def predict(
        self,
        readings: Sequence[Dict[str, Any]],
    ) -> Tuple[Optional[PredictionsPayload], Optional[str]]:
        """Return (PredictionsPayload, None) or (None, reason) when data/models are missing."""
        if not self._ensure_loaded():
            return None, "model_not_trained"

        if len(readings) < MIN_HISTORY_FOR_FEATURES:
            return None, "insufficient_data"

        vec = build_feature_vector(readings)
        raw_pred = self._model.predict([vec])[0]
        meta = self._metadata or {}

        crop_risk: Optional[str] = None
        if self._classifier is not None:
            label_map = meta.get("crop_risk_labels") or DEFAULT_RISK_LABELS
            raw_risk = str(int(self._classifier.predict([vec])[0]))
            crop_risk = label_map.get(raw_risk)

        payload = PredictionsPayload(
            temperature_plus_15m=round(float(raw_pred[0]), 2),
            temperature_plus_30m=round(float(raw_pred[1]), 2),
            humidity_plus_15m=round(float(raw_pred[2]), 2),
            humidity_plus_30m=round(float(raw_pred[3]), 2),
            crop_risk=crop_risk,  # type: ignore[arg-type]
            model_version=str(meta.get("model_version", "unknown")),
            trained_on=meta.get("trained_on", "synthetic"),
            sample_count=int(meta.get("sample_count", 0)),
            is_synthetic=bool(meta.get("is_synthetic", True)),
            benchmark=meta.get("benchmark"),
            generated_at=datetime.now(timezone.utc),
        )
        return payload, None
