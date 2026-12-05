"""Pydantic v2 schemas for the synchronized Digital Twin state."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.ai import PredictionsPayload
from backend.app.schemas.alert import AlertItem
from backend.app.schemas.control import OperatingMode

VentilationStatus = Literal["IDLE", "PENDING", "ACKNOWLEDGED", "FAILED", "EXPIRED"]
ConnectionStatus = Literal["ONLINE", "STALE", "OFFLINE"]


class VentilationState(BaseModel):
    """Tracks requested vs hardware-confirmed servo louver position."""

    model_config = ConfigDict(extra="forbid")

    requested_angle: int = Field(..., ge=0, le=90)
    confirmed_angle: int = Field(..., ge=0, le=90)
    status: VentilationStatus


class TwinState(BaseModel):
    """Authoritative Digital Twin state matching firebase/schemas/twin_state.schema.json."""

    model_config = ConfigDict(extra="forbid")

    greenhouse_id: str = Field(..., pattern=r"^GH_[0-9]{3,}$")
    temperature: float
    air_humidity: float
    soil_moisture: float
    light_intensity: float
    ventilation: VentilationState
    mode: OperatingMode
    connection_status: ConnectionStatus
    last_sync: datetime
    active_alerts: List[AlertItem] = Field(default_factory=list)
    predictions: Optional[PredictionsPayload] = None
