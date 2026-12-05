"""Unit tests for Phase 4 Pydantic v2 domain schemas and sanity bounds."""

from datetime import datetime, timezone
import math
import pytest
from pydantic import ValidationError

from backend.app.schemas import (
    CommandAck,
    CommandPayload,
    DeviceStatus,
    NormalizedTelemetry,
    TelemetryPayload,
    TwinState,
    VentilationState,
)


def _valid_telemetry_dict(**overrides: object) -> dict:
    base = {
        "greenhouse_id": "GH_001",
        "temperature": 28.5,
        "air_humidity": 65.0,
        "soil_humidity": 55.0,
        "light_intensity": 750.0,
        "ventilation_angle": 30,
        "last_command_id": None,
        "timestamp": "2026-11-14T10:00:00Z",
    }
    base.update(overrides)
    return base


def test_telemetry_payload_valid() -> None:
    model = TelemetryPayload(**_valid_telemetry_dict())
    assert model.greenhouse_id == "GH_001"
    assert model.temperature == 28.5
    assert model.timestamp.tzinfo == timezone.utc


@pytest.mark.parametrize(
    "field,bad_value",
    [
        ("temperature", -25.0),
        ("temperature", 75.0),
        ("temperature", math.nan),
        ("air_humidity", -1.0),
        ("air_humidity", 101.0),
        ("soil_humidity", -0.1),
        ("soil_humidity", 100.5),
        ("light_intensity", -5.0),
        ("light_intensity", 120000.0),
        ("ventilation_angle", -1),
        ("ventilation_angle", 91),
        ("greenhouse_id", "BAD_ID"),
    ],
)
def test_telemetry_payload_rejects_out_of_bounds(field: str, bad_value: object) -> None:
    with pytest.raises(ValidationError):
        TelemetryPayload(**_valid_telemetry_dict(**{field: bad_value}))


def test_telemetry_payload_forbids_extra_fields() -> None:
    with pytest.raises(ValidationError):
        TelemetryPayload(**_valid_telemetry_dict(unexpected_field=123))


def test_normalized_telemetry_flags_unsynced_clock() -> None:
    payload = TelemetryPayload(**_valid_telemetry_dict(timestamp="1970-01-01T00:00:10Z"))
    server_now = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)

    normalized = NormalizedTelemetry.from_payload(payload, server_received_at=server_now)
    assert normalized.clock_synchronized is False
    assert normalized.effective_timestamp == server_now
    assert normalized.device_timestamp.year == 1970


def test_normalized_telemetry_preserves_valid_clock() -> None:
    payload = TelemetryPayload(**_valid_telemetry_dict(timestamp="2026-12-03T11:59:55Z"))
    server_now = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)

    normalized = NormalizedTelemetry.from_payload(payload, server_received_at=server_now)
    assert normalized.clock_synchronized is True
    assert normalized.effective_timestamp == normalized.device_timestamp


def test_command_ack_and_twin_state_contracts() -> None:
    cmd = CommandPayload(
        command_id="CMD_001",
        type="SET_VENTILATION_ANGLE",
        target_angle=90,
        created_at="2026-12-03T12:00:00Z",
        status="PENDING",
    )
    ack = CommandAck(
        command_id=cmd.command_id,
        applied_angle=90,
        status="ACKNOWLEDGED",
        acked_at="2026-12-03T12:00:02Z",
    )
    status = DeviceStatus(
        greenhouse_id="GH_001",
        uptime_seconds=120,
        wifi_rssi=-55,
        firmware_version="1.0.0",
        clock_synchronized=True,
        free_heap_bytes=180000,
        status="ONLINE",
        timestamp="2026-12-03T12:00:02Z",
    )
    twin = TwinState(
        greenhouse_id="GH_001",
        temperature=29.0,
        air_humidity=60.0,
        soil_moisture=50.0,
        light_intensity=800.0,
        ventilation=VentilationState(requested_angle=90, confirmed_angle=90, status="ACKNOWLEDGED"),
        mode="AUTOMATIC",
        connection_status="ONLINE",
        last_sync=status.timestamp,
        active_alerts=[],
        predictions=None,
    )
    assert ack.applied_angle == 90
    assert twin.ventilation.confirmed_angle == 90
