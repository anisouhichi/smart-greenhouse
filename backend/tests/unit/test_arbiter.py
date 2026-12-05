"""Unit tests for ControlArbiter, DigitalTwin, AlertService, and Simulation isolation."""

from datetime import datetime, timedelta, timezone
import pytest

from backend.app.control.arbiter import ControlArbiter, SimulationIsolationError
from backend.app.database.mock_adapter import MockTransport
from backend.app.digital_twin.twin_state import DigitalTwin
from backend.app.schemas.control import CommandAck
from backend.app.schemas.telemetry import NormalizedTelemetry, TelemetryPayload
from backend.app.services.alert_service import AlertService


def _make_normalized(
    temperature: float,
    air_humidity: float = 60.0,
    soil_humidity: float = 50.0,
    ventilation_angle: int = 0,
    ts: datetime | None = None,
) -> NormalizedTelemetry:
    now = ts or datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)
    payload = TelemetryPayload(
        greenhouse_id="GH_001",
        temperature=temperature,
        air_humidity=air_humidity,
        soil_humidity=soil_humidity,
        light_intensity=800.0,
        ventilation_angle=ventilation_angle,
        last_command_id=None,
        timestamp=now,
    )
    return NormalizedTelemetry.from_payload(payload, server_received_at=now)


async def test_38c_automatic_queues_open_command_and_reconciles_ack() -> None:
    transport = MockTransport(auto_ack=False)
    twin = DigitalTwin("GH_001")
    alerts = AlertService()
    arbiter = ControlArbiter(twin=twin, alerts=alerts, transport=transport)

    t0 = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)
    cmd = await arbiter.process_telemetry(_make_normalized(38.0, ts=t0), now=t0)

    assert cmd is not None
    assert cmd.target_angle == 90
    assert cmd.status == "PENDING"
    assert twin.state.ventilation.requested_angle == 90
    assert twin.state.ventilation.confirmed_angle == 0
    assert twin.state.ventilation.status == "PENDING"

    pending = await transport.get_pending_command("GH_001")
    assert pending is not None and pending.command_id == cmd.command_id

    ack = CommandAck(
        command_id=cmd.command_id,
        applied_angle=90,
        status="ACKNOWLEDGED",
        acked_at=t0 + timedelta(seconds=2),
    )
    await transport.submit_ack("GH_001", ack)
    twin.apply_command_ack(ack)

    assert twin.state.ventilation.confirmed_angle == 90
    assert twin.state.ventilation.status == "ACKNOWLEDGED"
    assert await transport.get_pending_command("GH_001") is None


async def test_simulation_mode_never_queues_hardware_command() -> None:
    transport = MockTransport(auto_ack=False)
    twin = DigitalTwin("GH_001")
    alerts = AlertService()
    arbiter = ControlArbiter(twin=twin, alerts=alerts, transport=transport)

    twin.set_mode("SIMULATION")
    t0 = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)

    # 1. Automatic telemetry at 40°C must queue zero commands in SIMULATION mode
    cmd = await arbiter.process_telemetry(_make_normalized(40.0, ts=t0), now=t0)
    assert cmd is None
    assert await transport.get_pending_command("GH_001") is None

    # 2. Manual command dispatch must be structurally rejected
    with pytest.raises(SimulationIsolationError):
        await arbiter.dispatch_manual_command(90, now=t0)
    assert await transport.get_pending_command("GH_001") is None

    # 3. Scenario injection runs strictly on detached snapshot
    sim_result = arbiter.run_simulation_scenario(temperature_override=42.0)
    assert sim_result["status"] == "APPLIED_TO_SANDBOX"
    assert sim_result["hysteresis_decision"]["target_angle"] == 90
    assert twin.state.ventilation.requested_angle == 0
    assert await transport.get_pending_command("GH_001") is None


async def test_stale_data_suppresses_automatic_control_and_raises_alert() -> None:
    transport = MockTransport(auto_ack=False)
    twin = DigitalTwin("GH_001")
    alerts = AlertService()
    arbiter = ControlArbiter(twin=twin, alerts=alerts, transport=transport)

    t0 = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)
    # Apply high temp directly to twin without calling automatic yet, then advance clock >30s
    twin.apply_telemetry(_make_normalized(38.0, ts=t0))

    t_stale = t0 + timedelta(seconds=35)
    cmd = await arbiter.evaluate_automatic(now=t_stale)
    assert cmd is None
    assert twin.state.connection_status == "STALE"
    assert any(a.type == "DEVICE_STALE" and a.status == "ACTIVE" for a in alerts.get_active_alerts())

    t_offline = t0 + timedelta(seconds=65)
    await arbiter.evaluate_automatic(now=t_offline)
    assert twin.state.connection_status == "OFFLINE"
    assert any(a.type == "DEVICE_OFFLINE" and a.status == "ACTIVE" for a in alerts.get_active_alerts())


async def test_alert_deduplication_and_auto_resolution() -> None:
    transport = MockTransport(auto_ack=True)
    twin = DigitalTwin("GH_001")
    alerts = AlertService()
    arbiter = ControlArbiter(twin=twin, alerts=alerts, transport=transport)

    t0 = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)
    await arbiter.process_telemetry(_make_normalized(38.0, ts=t0), now=t0)
    await arbiter.process_telemetry(_make_normalized(39.0, ventilation_angle=90, ts=t0 + timedelta(seconds=5)), now=t0 + timedelta(seconds=5))

    high_temp_alerts = [a for a in alerts.get_active_alerts() if a.type == "HIGH_TEMPERATURE"]
    assert len(high_temp_alerts) == 1

    # Return temperature to nominal -> auto-resolves alert
    t_cool = t0 + timedelta(seconds=25)
    await arbiter.process_telemetry(_make_normalized(26.0, ventilation_angle=90, ts=t_cool), now=t_cool)
    assert all(a.type != "HIGH_TEMPERATURE" for a in alerts.get_active_alerts())
    all_high_temp = [a for a in alerts.get_all_alerts() if a.type == "HIGH_TEMPERATURE"]
    assert len(all_high_temp) == 1
    assert all_high_temp[0].status == "RESOLVED"
    assert all_high_temp[0].resolved_at is not None
