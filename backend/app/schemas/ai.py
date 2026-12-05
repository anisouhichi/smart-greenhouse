"""Pydantic v2 schemas for ML predictions and anomaly detection outputs."""

from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class PredictionsPayload(BaseModel):
    """Multi-step microclimate forecast with explicit model provenance."""

    model_config = ConfigDict(extra="forbid")

    temperature_plus_15m: float
    temperature_plus_30m: float
    humidity_plus_15m: float
    humidity_plus_30m: float
    crop_risk: Optional[Literal["OPTIMAL", "MODERATE_STRESS", "HIGH_STRESS"]] = None
    model_version: str = Field(..., min_length=1)
    trained_on: Literal["synthetic", "real", "mixed"]
    sample_count: int = Field(..., ge=0)
    is_synthetic: bool
    benchmark: Optional[Dict[str, Any]] = None
    generated_at: datetime


class AnomalyItem(BaseModel):
    """Anomaly detection event emitted by IsolationForest."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    timestamp: datetime
    sensor: str = Field(..., min_length=1)
    value: float
    score: float
    type: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
