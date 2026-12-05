"""Pydantic v2 schemas for actuator commands, acknowledgments, and mode switches."""

from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

CommandType = Literal["SET_VENTILATION_ANGLE", "CALIBRATE_SERVO", "RESET_DEVICE"]
CommandStatus = Literal["PENDING", "PROCESSING", "ACKNOWLEDGED", "FAILED", "EXPIRED"]
AckStatus = Literal["ACKNOWLEDGED", "FAILED", "REJECTED"]
OperatingMode = Literal["AUTOMATIC", "MANUAL", "SIMULATION"]


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class CommandPayload(BaseModel):
    """Actuator command dispatched by backend to the device transport."""

    model_config = ConfigDict(extra="forbid")

    command_id: str = Field(..., min_length=1, description="Unique command identifier")
    type: CommandType
    target_angle: int = Field(..., ge=0, le=90, description="Desired servo angle (0-90 degrees)")
    created_at: datetime
    expires_at: Optional[datetime] = None
    status: CommandStatus

    @field_validator("created_at")
    @classmethod
    def normalize_created_at(cls, v: datetime) -> datetime:
        return _normalize_utc(v)

    @field_validator("expires_at")
    @classmethod
    def normalize_expires_at(cls, v: Optional[datetime]) -> Optional[datetime]:
        return _normalize_utc(v) if v is not None else None


class CommandAck(BaseModel):
    """Acknowledgment receipt returned by the ESP32 or simulator."""

    model_config = ConfigDict(extra="forbid")

    command_id: str = Field(..., min_length=1)
    applied_angle: int = Field(..., ge=0, le=90)
    status: AckStatus
    error_message: Optional[str] = None
    acked_at: datetime

    @field_validator("acked_at")
    @classmethod
    def normalize_acked_at(cls, v: datetime) -> datetime:
        return _normalize_utc(v)


class ControlRequest(BaseModel):
    """Manual servo actuation request from the dashboard/API."""

    target_angle: int = Field(..., ge=0, le=90, description="Target angle between 0 and 90 degrees")


class ModeRequest(BaseModel):
    """Operating mode transition request."""

    mode: OperatingMode
