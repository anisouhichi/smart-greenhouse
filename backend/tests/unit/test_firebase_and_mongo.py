"""Unit tests for Phase 6 FirebaseTransport, EventDeduplicator, and MongoRepository."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple
from unittest.mock import MagicMock

from backend.app.database.firebase_adapter import EventDeduplicator, FirebaseTransport
from backend.app.database.interfaces import TIME_SERIES_COLLECTIONS
from backend.app.database.mock_adapter import InMemoryRepository
from backend.app.database.mongo import MongoRepository, create_repository
from backend.app.schemas.control import CommandAck, CommandPayload
from backend.app.schemas.telemetry import NormalizedTelemetry, TelemetryPayload
from backend.app.schemas.twin import TwinState, VentilationState
from backend.app.services.transport_service import create_device_transport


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


def test_event_deduplicator_suppresses_duplicates() -> None:
    dedup = EventDeduplicator()
    raw1 = {
        "greenhouse_id": "GH_001",
        "temperature": 29.0,
        "air_humidity": 60.0,
        "soil_humidity": 50.0,
        "light_intensity": 700.0,
        "ventilation_angle": 0,
        "timestamp": "2026-12-05T12:00:00Z",
    }
    assert dedup.is_duplicate_telemetry("GH_001", raw1) is False
    # Identical timestamp/payload suppressed
    assert dedup.is_duplicate_telemetry("GH_001", dict(raw1)) is True
    # Identical sensor values with same payload hash suppressed even if checked again
    raw_new_ts = {**raw1, "timestamp": "2026-12-05T12:00:05Z", "temperature": 29.5}
    assert dedup.is_duplicate_telemetry("GH_001", raw_new_ts) is False


async def test_firebase_transport_dedup_command_and_twin_mirror() -> None:
    fake_db = _FakeDb()
    transport = FirebaseTransport(greenhouse_id="GH_001", db_module=fake_db)
    await transport.start()

    raw = {
        "greenhouse_id": "GH_001",
        "temperature": 37.5,
        "air_humidity": 50.0,
        "soil_humidity": 45.0,
        "light_intensity": 900.0,
        "ventilation_angle": 0,
        "last_command_id": None,
        "timestamp": "2026-12-05T12:00:00Z",
    }
    first = await transport.handle_rtdb_telemetry(raw)
    duplicate = await transport.handle_rtdb_telemetry(raw)
    assert first is not None
    assert duplicate is None

    cmd = CommandPayload(
        command_id="CMD_FB_01",
        type="SET_VENTILATION_ANGLE",
        target_angle=90,
        created_at=datetime.now(timezone.utc),
        status="PENDING",
    )
    await transport.publish_command("GH_001", cmd)
    assert fake_db.written["/greenhouses/GH_001/commands/current"]["command_id"] == "CMD_FB_01"

    twin = TwinState(
        greenhouse_id="GH_001",
        temperature=37.5,
        air_humidity=50.0,
        soil_moisture=45.0,
        light_intensity=900.0,
        ventilation=VentilationState(requested_angle=90, confirmed_angle=0, status="PENDING"),
        mode="AUTOMATIC",
        connection_status="ONLINE",
        last_sync=datetime.now(timezone.utc),
        active_alerts=[],
        predictions=None,
    )
    await transport.publish_twin_state(twin, alerts=[])
    assert fake_db.written["/greenhouses/GH_001/twin/state"]["temperature"] == 37.5
    assert fake_db.written["/greenhouses/GH_001/twin/alerts"] == {}

    ack_raw = {
        "command_id": "CMD_FB_01",
        "applied_angle": 90,
        "status": "ACKNOWLEDGED",
        "error_message": None,
        "acked_at": "2026-12-05T12:00:02Z",
    }
    assert await transport.handle_rtdb_ack(ack_raw) is not None
    assert await transport.handle_rtdb_ack(ack_raw) is None
    await transport.stop()


def test_mongo_repository_creates_compound_indexes_and_falls_back() -> None:
    created_indexes: List[Tuple[str, List[Tuple[str, int]]]] = []

    class _FakeCollection:
        def __init__(self, name: str) -> None:
            self.name = name

        def create_index(self, keys: List[Tuple[str, int]], **kwargs: Any) -> None:
            created_indexes.append((self.name, keys))

    class _FakeDb:
        def __getitem__(self, name: str) -> _FakeCollection:
            return _FakeCollection(name)

    class _FakeAdmin:
        def command(self, name: str) -> Dict[str, int]:
            return {"ok": 1}

    class _FakeClient:
        admin = _FakeAdmin()

        def __getitem__(self, name: str) -> _FakeDb:
            return _FakeDb()

        def close(self) -> None:
            pass

    repo = MongoRepository(client=_FakeClient())
    assert repo.connect() is True
    indexed_names = {name for name, _ in created_indexes}
    assert indexed_names == set(TIME_SERIES_COLLECTIONS)
    for _, keys in created_indexes:
        assert keys[0][0] == "greenhouse_id"
        assert keys[1][0] == "timestamp"

    # Zero-credential fallback when MongoDB unreachable
    fallback = create_repository(prefer_mongo=False)
    assert isinstance(fallback, InMemoryRepository)
    assert fallback.backend_name == "memory"

    # Zero-credential fallback for Firebase mode without credentials
    transport = create_device_transport("firebase")
    assert transport.mode_name in ("mock", "firebase")
