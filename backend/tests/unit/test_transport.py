"""Unit tests for DeviceTransport, MockTransport, and HttpTransport."""

from datetime import datetime, timedelta, timezone
import pytest

from backend.app.database.mock_adapter import MockTransport
from backend.app.schemas.control import CommandAck, CommandPayload
from backend.app.schemas.telemetry import NormalizedTelemetry, TelemetryPayload
from backend.app.services.transport_service import HttpTransport, create_device_transport


def _make_telemetry(temp: float = 28.5) -> TelemetryPayload:
    return TelemetryPayload(
        greenhouse_id="GH_001",
        temperature=temp,
        air_humidity=62.0,
        soil_humidity=54.0,
        light_intensity=800.0,
        ventilation_angle=0,
        last_command_id=None,
        timestamp=datetime.now(timezone.utc),
    )


async def test_mock_and_http_transport_ingest_and_callbacks() -> None:
    for transport in (MockTransport(), HttpTransport()):
        seen: list[NormalizedTelemetry] = []

        async def _on_reading(item: NormalizedTelemetry) -> None:
            seen.append(item)

        transport.on_telemetry(_on_reading)
        await transport.start()
        assert transport.is_running is True

        normalized = await transport.ingest_telemetry(_make_telemetry(31.2))
        latest = await transport.get_latest_telemetry("GH_001")
        assert latest is not None
        assert latest.payload.temperature == 31.2
        assert len(seen) == 1
        assert seen[0] == normalized

        await transport.stop()
        assert transport.is_running is False


async def test_single_outstanding_command_invariant() -> None:
    transport = HttpTransport()
    cmd1 = CommandPayload(
        command_id="CMD_001",
        type="SET_VENTILATION_ANGLE",
        target_angle=90,
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
        status="PENDING",
    )
    await transport.publish_command("GH_001", cmd1)

    # Second active command must fail while CMD_001 is still PENDING
    cmd2 = cmd1.model_copy(update={"command_id": "CMD_002"})
    with pytest.raises(RuntimeError, match="Outstanding command"):
        await transport.publish_command("GH_001", cmd2)

    # Submitting ACK frees the command slot
    await transport.submit_ack(
        "GH_001",
        CommandAck(
            command_id="CMD_001",
            applied_angle=90,
            status="ACKNOWLEDGED",
            acked_at=datetime.now(timezone.utc),
        ),
    )
    assert await transport.get_pending_command("GH_001") is None
    await transport.publish_command("GH_001", cmd2)
    pending = await transport.get_pending_command("GH_001")
    assert pending is not None
    assert pending.command_id == "CMD_002"


async def test_mock_transport_auto_ack() -> None:
    transport = MockTransport(auto_ack=True)
    cmd = CommandPayload(
        command_id="CMD_AUTO",
        type="SET_VENTILATION_ANGLE",
        target_angle=45,
        created_at=datetime.now(timezone.utc),
        status="PENDING",
    )
    await transport.publish_command("GH_001", cmd)
    ack = await transport.get_latest_ack("GH_001")
    assert ack is not None
    assert ack.command_id == "CMD_AUTO"
    assert ack.applied_angle == 45
    assert ack.status == "ACKNOWLEDGED"


def test_transport_factory_modes() -> None:
    assert create_device_transport("mock").mode_name == "mock"
    assert create_device_transport("http").mode_name == "http"
    # Phase 6 FirebaseTransport fallback must still start cleanly without credentials
    assert create_device_transport("firebase").mode_name == "mock"
