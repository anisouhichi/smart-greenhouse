"""Pydantic v2 schemas for ESP32 telemetry, device status, and ingestion responses."""

from datetime import datetime, timezone
import math
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.core.config import settings

MIN_VALID_CLOCK_YEAR = 2024


def _ensure_finite(value: float, field_name: str) -> float:
    """Reject NaN/Inf floats that JSON parsers or embedded sensors can emit."""
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number")
    return value


def _normalize_utc(dt: datetime) -> datetime:
    """Normalize datetimes to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class TelemetryPayload(BaseModel):
    """Telemetry reading published by the ESP32 or HTTP simulator."""

    model_config = ConfigDict(extra="forbid")

    greenhouse_id: str = Field(..., pattern=r"^GH_[0-9]{3,}$", description="Unique greenhouse unit identifier")
    temperature: float = Field(..., description="Ambient air temperature in °C")
    air_humidity: float = Field(..., description="Relative air humidity in % RH")
    soil_humidity: float = Field(..., description="Calibrated soil moisture in %")
    light_intensity: float = Field(..., description="Ambient light intensity in Lux")
    ventilation_angle: int = Field(..., ge=0, le=90, description="Current servo louver angle in degrees (0-90)")
    last_command_id: Optional[str] = Field(default=None, description="Last executed command ID, or null")
    timestamp: datetime = Field(..., description="UTC ISO-8601 timestamp reported by device")

    @field_validator("temperature")
    @classmethod
    def validate_temperature_bounds(cls, v: float) -> float:
        _ensure_finite(v, "temperature")
        if v < settings.TEMP_MIN or v > settings.TEMP_MAX:
            raise ValueError(
                f"temperature {v}°C outside sanity bounds [{settings.TEMP_MIN}, {settings.TEMP_MAX}]"
            )
        return v

    @field_validator("air_humidity")
    @classmethod
    def validate_air_humidity_bounds(cls, v: float) -> float:
        _ensure_finite(v, "air_humidity")
        if v < settings.HUMIDITY_MIN or v > settings.HUMIDITY_MAX:
            raise ValueError(
                f"air_humidity {v}% outside sanity bounds [{settings.HUMIDITY_MIN}, {settings.HUMIDITY_MAX}]"
            )
        return v

    @field_validator("soil_humidity")
    @classmethod
    def validate_soil_humidity_bounds(cls, v: float) -> float:
        _ensure_finite(v, "soil_humidity")
        if v < settings.SOIL_MOISTURE_MIN or v > settings.SOIL_MOISTURE_MAX:
            raise ValueError(
                f"soil_humidity {v}% outside sanity bounds [{settings.SOIL_MOISTURE_MIN}, {settings.SOIL_MOISTURE_MAX}]"
            )
        return v

    @field_validator("light_intensity")
    @classmethod
    def validate_light_bounds(cls, v: float) -> float:
        _ensure_finite(v, "light_intensity")
        if v < settings.LIGHT_MIN or v > settings.LIGHT_MAX:
            raise ValueError(
                f"light_intensity {v} Lux outside sanity bounds [{settings.LIGHT_MIN}, {settings.LIGHT_MAX}]"
            )
        return v

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, v: datetime) -> datetime:
        return _normalize_utc(v)


class DeviceStatus(BaseModel):
    """Heartbeat and diagnostics payload reported by the edge device."""

    model_config = ConfigDict(extra="forbid")

    greenhouse_id: str = Field(..., pattern=r"^GH_[0-9]{3,}$")
    uptime_seconds: int = Field(..., ge=0)
    wifi_rssi: Optional[int] = Field(default=None, le=0)
    firmware_version: str = Field(..., min_length=1)
    clock_synchronized: Optional[bool] = Field(default=None)
    free_heap_bytes: Optional[int] = Field(default=None, ge=0)
    status: Literal["ONLINE", "DEGRADED", "ERROR"]
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, v: datetime) -> datetime:
        return _normalize_utc(v)


class NormalizedTelemetry(BaseModel):
    """Telemetry enriched with server reception time and NTP clock validity."""

    payload: TelemetryPayload
    device_timestamp: datetime
    server_received_at: datetime
    effective_timestamp: datetime
    clock_synchronized: bool

    @classmethod
    def from_payload(
        cls,
        payload: TelemetryPayload,
        server_received_at: Optional[datetime] = None,
    ) -> "NormalizedTelemetry":
        """Build a normalized record, falling back to server time if the ESP32 NTP clock is unsynced."""
        received = _normalize_utc(server_received_at or datetime.now(timezone.utc))
        device_ts = _normalize_utc(payload.timestamp)
        clock_ok = device_ts.year >= MIN_VALID_CLOCK_YEAR
        effective = device_ts if clock_ok else received
        return cls(
            payload=payload,
            device_timestamp=device_ts,
            server_received_at=received,
            effective_timestamp=effective,
            clock_synchronized=clock_ok,
        )


class TelemetryIngestResponse(BaseModel):
    """HTTP 201 response returned after successful telemetry ingestion."""

    status: Literal["accepted"] = "accepted"
    greenhouse_id: str
    device_timestamp: datetime
    server_received_at: datetime
    effective_timestamp: datetime
    clock_synchronized: bool
    transport_mode: str
