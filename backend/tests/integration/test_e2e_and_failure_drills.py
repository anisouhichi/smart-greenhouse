"""Phase 9 End-to-End Synchronization & Failure Drill Integration Tests."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from unittest.mock import MagicMock

from backend.app.database.firebase_adapter import FirebaseTransport
from backend.app.database.mock_adapter import InMemoryRepository
from backend.app.schemas.control import CommandAck
from backend.app.schemas.telemetry import TelemetryPayload
from backend.app.services.greenhouse_service import GreenhouseService
from backend.app.services.transport_service import HttpTransport


class _FakeRef:
    def __init__(self, store: Dict[str, Any], path: str) -> None:
        self._store = store
        self._path = path

    def set(self, value: Any) -> None:
        self._store[self._path] = value

    def listen(self, callback: Any) -> MagicMock:
        return MagicMock()


class _FakeDb:
    def __init__(self) -> None:
        self.written: Dict[str, Any] = {}

    def reference(self, path: str) -> _FakeRef:
        return _FakeRef(self.written, path)


async def test_e2e_closed_loop_three_consecutive_runs() -> None:
    """Acceptance Gate: 3 consecutive closed-loop runs without intervention."""
    for run in range(3):
        transport = HttpTransport()
        repo = InMemoryRepository()
        repo.connect()
        service = GreenhouseService(transport=transport, repository=repo)
        await transport.start()

        try:
            t0 = datetime(2026, 12, 5, 12, run * 10, 0, tzinfo=timezone.utc)
            # 1. High temperature telemetry triggers alert + OPEN (90°) command
            await transport.ingest_telemetry(
                TelemetryPayload(
                    greenhouse_id="GH_001",
                    temperature=38.5,
                    air_humidity=45.0,
                    soil_humidity=50.0,
                    light_intensity=950.0,
                    ventilation_angle=0,
                    timestamp=t0,
                )
            )
            assert service.twin.state.temperature == 38.5
            assert service.twin.state.ventilation.requested_angle == 90
            assert service.twin.state.ventilation.status == "PENDING"
            assert any(a.type == "HIGH_TEMPERATURE" for a in service.twin.state.active_alerts)

            # 2. Device executes and submits ACK
            pending = await transport.get_pending_command("GH_001")
            assert pending is not None
            await service.process_ack(
                CommandAck(
                    command_id=pending.command_id,
                    applied_angle=90,
                    status="ACKNOWLEDGED",
                    acked_at=t0 + timedelta(seconds=2),
                )
            )
            assert service.twin.state.ventilation.confirmed_angle == 90
            assert service.twin.state.ventilation.status == "ACKNOWLEDGED"

            # 3. Cooling telemetry past dwell time resolves alert & closes vents
            t_cool = t0 + timedelta(seconds=25)
            await transport.ingest_telemetry(
                TelemetryPayload(
                    greenhouse_id="GH_001",
                    temperature=26.0,
                    air_humidity=68.0,
                    soil_humidity=50.0,
                    light_intensity=600.0,
                    ventilation_angle=90,
                    timestamp=t_cool,
                )
            )
            assert all(a.type != "HIGH_TEMPERATURE" for a in service.twin.state.active_alerts)
            close_cmd = await transport.get_pending_command("GH_001")
            assert close_cmd is not None and close_cmd.target_angle == 0

            await service.process_ack(
                CommandAck(
                    command_id=close_cmd.command_id,
                    applied_angle=0,
                    status="ACKNOWLEDGED",
                    acked_at=t_cool + timedelta(seconds=2),
                )
            )
            assert service.twin.state.ventilation.confirmed_angle == 0
            assert service.twin.state.ventilation.status == "ACKNOWLEDGED"
        finally:
            await transport.stop()
            repo.close()


async def test_failure_drill_1_backend_restart_recovers_twin_state() -> None:
    """Drill 1: Killing and reviving GreenhouseService restores latest persisted twin state."""
    repo = InMemoryRepository()
    repo.connect()
    transport1 = HttpTransport()
    service1 = GreenhouseService(transport=transport1, repository=repo)
    await transport1.start()

    t0 = datetime(2026, 12, 5, 13, 0, 0, tzinfo=timezone.utc)
    await transport1.ingest_telemetry(
        TelemetryPayload(
            greenhouse_id="GH_001",
            temperature=37.4,
            air_humidity=51.0,
            soil_humidity=46.0,
            light_intensity=890.0,
            ventilation_angle=0,
            timestamp=t0,
        )
    )
    pending = await transport1.get_pending_command("GH_001")
    assert pending is not None
    await service1.process_ack(
        CommandAck(
            command_id=pending.command_id,
            applied_angle=90,
            status="ACKNOWLEDGED",
            acked_at=t0 + timedelta(seconds=2),
        )
    )
    await transport1.stop()

    # Simulate process restart with a fresh transport & service instance backed by same repo
    transport2 = HttpTransport()
    revived_service = GreenhouseService(transport=transport2, repository=repo)
    assert revived_service.twin.state.temperature == 37.4
    assert revived_service.twin.state.air_humidity == 51.0
    assert revived_service.twin.state.soil_moisture == 46.0
    assert revived_service.twin.state.ventilation.confirmed_angle == 90
    assert revived_service.twin.state.ventilation.status == "ACKNOWLEDGED"
    repo.close()


async def test_failure_drill_2_wifi_drop_stale_offline_and_recovery() -> None:
    """Drill 2: Edge Wi-Fi disconnect transitions ONLINE -> STALE -> OFFLINE and recovers."""
    transport = HttpTransport()
    repo = InMemoryRepository()
    repo.connect()
    service = GreenhouseService(transport=transport, repository=repo)
    await transport.start()

    t0 = datetime(2026, 12, 5, 14, 0, 0, tzinfo=timezone.utc)
    await transport.ingest_telemetry(
        TelemetryPayload(
            greenhouse_id="GH_001",
            temperature=29.0,
            air_humidity=60.0,
            soil_humidity=55.0,
            light_intensity=750.0,
            ventilation_angle=0,
            timestamp=t0,
        )
    )
    # Force _last_telemetry_at deterministic for clock-advance checks
    service.twin._last_telemetry_at = t0

    await service.refresh_liveness(now=t0 + timedelta(seconds=35))
    assert service.twin.state.connection_status == "STALE"
    assert any(a.type == "DEVICE_STALE" for a in service.twin.state.active_alerts)

    await service.refresh_liveness(now=t0 + timedelta(seconds=65))
    assert service.twin.state.connection_status == "OFFLINE"
    assert any(a.type == "DEVICE_OFFLINE" for a in service.twin.state.active_alerts)

    # Automatic actuation must remain suppressed while offline
    assert await service.arbiter.evaluate_automatic(now=t0 + timedelta(seconds=65)) is None

    # Wi-Fi reconnects -> fresh telemetry restores ONLINE and auto-resolves connection alerts
    await transport.ingest_telemetry(
        TelemetryPayload(
            greenhouse_id="GH_001",
            temperature=30.5,
            air_humidity=58.0,
            soil_humidity=54.0,
            light_intensity=780.0,
            ventilation_angle=0,
            timestamp=datetime.now(timezone.utc),
        )
    )
    assert service.twin.state.connection_status == "ONLINE"
    assert all(a.type not in ("DEVICE_STALE", "DEVICE_OFFLINE") for a in service.twin.state.active_alerts)
    await transport.stop()
    repo.close()


async def test_failure_drill_3_expired_command_frees_queue_for_recovery() -> None:
    """Drill 3: Missing ACK past TTL expires command cleanly without deadlocking future commands."""
    transport = HttpTransport()
    repo = InMemoryRepository()
    repo.connect()
    service = GreenhouseService(transport=transport, repository=repo)
    await transport.start()

    t0 = datetime(2026, 12, 5, 15, 0, 0, tzinfo=timezone.utc)
    service.twin.set_mode("MANUAL")
    cmd1 = await service.arbiter.dispatch_manual_command(90, now=t0)
    assert service.twin.state.ventilation.status == "PENDING"

    # Advance past COMMAND_TTL_SECONDS (60s) without an ACK
    await service.refresh_liveness(now=t0 + timedelta(seconds=65))
    assert service.twin.state.ventilation.status == "EXPIRED"
    assert repo.get_command_history("GH_001")[0]["status"] == "EXPIRED"

    # Queue must now be unlocked for a recovery command
    cmd2 = await service.arbiter.dispatch_manual_command(45, now=t0 + timedelta(seconds=70))
    assert cmd2.command_id != cmd1.command_id
    assert service.twin.state.ventilation.requested_angle == 45
    assert service.twin.state.ventilation.status == "PENDING"
    await transport.stop()
    repo.close()


async def test_failure_drill_4_duplicate_event_suppression() -> None:
    """Drill 4: Duplicate RTDB telemetry and ACK deliveries are idempotently suppressed."""
    fake_db = _FakeDb()
    transport = FirebaseTransport(greenhouse_id="GH_001", db_module=fake_db)
    repo = InMemoryRepository()
    repo.connect()
    service = GreenhouseService(transport=transport, repository=repo)
    await transport.start()

    try:
        raw_z = {
            "greenhouse_id": "GH_001",
            "temperature": 38.0,
            "air_humidity": 52.0,
            "soil_humidity": 50.0,
            "light_intensity": 900.0,
            "ventilation_angle": 0,
            "last_command_id": None,
            "timestamp": "2026-12-05T16:00:00Z",
        }
        raw_plus00 = {**raw_z, "timestamp": "2026-12-05T16:00:00+00:00"}

        assert await transport.handle_rtdb_telemetry(raw_z) is not None
        assert await transport.handle_rtdb_telemetry(raw_z) is None
        assert await transport.handle_rtdb_telemetry(raw_plus00) is None
        assert len(repo.get_readings("GH_001")) == 1

        cmds = repo.get_command_history("GH_001")
        assert len(cmds) == 1
        ack_payload = {
            "command_id": cmds[0]["command_id"],
            "applied_angle": 90,
            "status": "ACKNOWLEDGED",
            "error_message": None,
            "acked_at": "2026-12-05T16:00:02Z",
        }
        assert await transport.handle_rtdb_ack(ack_payload) is not None
        assert await transport.handle_rtdb_ack(ack_payload) is None
        assert service.twin.state.ventilation.confirmed_angle == 90
    finally:
        await transport.stop()
        repo.close()
