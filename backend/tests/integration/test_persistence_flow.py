"""Integration test verifying Firebase RTDB -> DigitalTwin -> Mongo/InMemory persistence loop."""

from datetime import datetime, timezone
from typing import Any, Dict
from unittest.mock import MagicMock

from backend.app.database.firebase_adapter import FirebaseTransport
from backend.app.database.mock_adapter import InMemoryRepository
from backend.app.services.greenhouse_service import GreenhouseService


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


async def test_wokwi_telemetry_flows_to_repository_and_twin_state_node() -> None:
    fake_db = _FakeDb()
    transport = FirebaseTransport(greenhouse_id="GH_001", db_module=fake_db)
    repo = InMemoryRepository()
    repo.connect()
    service = GreenhouseService(transport=transport, repository=repo)
    await transport.start()

    try:
        await transport.handle_rtdb_telemetry(
            {
                "greenhouse_id": "GH_001",
                "temperature": 38.2,
                "air_humidity": 48.0,
                "soil_humidity": 52.0,
                "light_intensity": 1000.0,
                "ventilation_angle": 0,
                "last_command_id": None,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

        # Verify reading persisted and command queued to RTDB + control_history
        readings = repo.get_readings("GH_001")
        assert len(readings) == 1
        assert readings[0]["temperature"] == 38.2

        cmds = repo.get_command_history("GH_001")
        assert len(cmds) == 1
        assert cmds[0]["target_angle"] == 90
        assert cmds[0]["status"] == "PENDING"
        assert "/greenhouses/GH_001/commands/current" in fake_db.written
        assert fake_db.written["/greenhouses/GH_001/twin/state"]["ventilation"]["requested_angle"] == 90

        # Simulate ESP32 writing ACK back to RTDB
        cmd_id = cmds[0]["command_id"]
        await transport.handle_rtdb_ack(
            {
                "command_id": cmd_id,
                "applied_angle": 90,
                "status": "ACKNOWLEDGED",
                "error_message": None,
                "acked_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        updated_cmds = repo.get_command_history("GH_001")
        assert updated_cmds[0]["status"] == "ACKNOWLEDGED"
        assert fake_db.written["/greenhouses/GH_001/twin/state"]["ventilation"]["confirmed_angle"] == 90
    finally:
        await transport.stop()
        repo.close()
