"""Deterministic in-memory MockTransport and InMemoryRepository adapters."""

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.app.core.config import settings
from backend.app.database.interfaces import InMemoryDeviceTransport, TelemetryRepository
from backend.app.schemas.control import CommandAck, CommandPayload
from backend.app.schemas.telemetry import NormalizedTelemetry, TelemetryPayload


class MockTransport(InMemoryDeviceTransport):
    """In-memory deterministic transport fixture with optional auto-ACK."""

    def __init__(self, auto_ack: bool = False, max_history: int = 1000) -> None:
        super().__init__(max_history=max_history)
        self.auto_ack = auto_ack

    @property
    def mode_name(self) -> str:
        return "mock"

    async def seed_default_reading(
        self,
        greenhouse_id: str = settings.GREENHOUSE_ID,
        temperature: float = 28.5,
        air_humidity: float = 64.2,
        soil_humidity: float = 55.0,
        light_intensity: float = 850.0,
        ventilation_angle: int = 0,
    ) -> NormalizedTelemetry:
        """Populate a deterministic baseline reading for offline development."""
        payload = TelemetryPayload(
            greenhouse_id=greenhouse_id,
            temperature=temperature,
            air_humidity=air_humidity,
            soil_humidity=soil_humidity,
            light_intensity=light_intensity,
            ventilation_angle=ventilation_angle,
            last_command_id=None,
            timestamp=datetime.now(timezone.utc),
        )
        return await self.ingest_telemetry(payload)

    async def publish_command(self, greenhouse_id: str, command: CommandPayload) -> None:
        await super().publish_command(greenhouse_id, command)
        if self.auto_ack:
            ack = CommandAck(
                command_id=command.command_id,
                applied_angle=command.target_angle,
                status="ACKNOWLEDGED",
                error_message=None,
                acked_at=datetime.now(timezone.utc),
            )
            await self.submit_ack(greenhouse_id, ack)


class InMemoryRepository(TelemetryRepository):
    """Zero-credential in-memory fallback repository implementing Mongo collection shapes."""

    def __init__(self) -> None:
        self._collections: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self._connected = False

    @property
    def backend_name(self) -> str:
        return "memory"

    def connect(self) -> bool:
        self._connected = True
        return True

    def close(self) -> None:
        self._connected = False

    def save_reading(self, normalized: NormalizedTelemetry) -> None:
        p = normalized.payload
        self._collections["sensor_readings"].append(
            {
                "greenhouse_id": p.greenhouse_id,
                "timestamp": normalized.effective_timestamp,
                "device_timestamp": normalized.device_timestamp,
                "server_received_at": normalized.server_received_at,
                "clock_synchronized": normalized.clock_synchronized,
                "temperature": p.temperature,
                "air_humidity": p.air_humidity,
                "soil_humidity": p.soil_humidity,
                "light_intensity": p.light_intensity,
                "ventilation_angle": p.ventilation_angle,
                "last_command_id": p.last_command_id,
            }
        )

    def get_readings(
        self,
        greenhouse_id: str,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        rows = [
            r
            for r in self._collections["sensor_readings"]
            if r["greenhouse_id"] == greenhouse_id
            and (since is None or r["timestamp"] >= since)
        ]
        if limit <= 0:
            return []
        return rows[-limit:]

    def save_event(
        self,
        greenhouse_id: str,
        event_type: str,
        payload: Dict[str, Any],
        timestamp: Optional[datetime] = None,
    ) -> None:
        self._collections["greenhouse_events"].append(
            {
                "greenhouse_id": greenhouse_id,
                "event_type": event_type,
                "timestamp": timestamp or datetime.now(timezone.utc),
                "payload": dict(payload),
            }
        )

    def get_events(self, greenhouse_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        rows = [
            e for e in self._collections["greenhouse_events"] if e["greenhouse_id"] == greenhouse_id
        ]
        if limit <= 0:
            return []
        return list(reversed(rows[-limit:]))

    def save_command(self, greenhouse_id: str, command: CommandPayload) -> None:
        self._collections["control_history"].append(
            {
                "greenhouse_id": greenhouse_id,
                "command_id": command.command_id,
                "type": command.type,
                "target_angle": command.target_angle,
                "status": command.status,
                "timestamp": command.created_at,
                "expires_at": command.expires_at,
                "applied_angle": None,
                "acked_at": None,
            }
        )

    def update_command_status(
        self,
        greenhouse_id: str,
        command_id: str,
        status: str,
        ack: Optional[CommandAck] = None,
    ) -> None:
        for row in reversed(self._collections["control_history"]):
            if row["greenhouse_id"] == greenhouse_id and row["command_id"] == command_id:
                row["status"] = status
                if ack is not None:
                    row["applied_angle"] = ack.applied_angle
                    row["acked_at"] = ack.acked_at
                break

    def get_command_history(self, greenhouse_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        rows = [
            c for c in self._collections["control_history"] if c["greenhouse_id"] == greenhouse_id
        ]
        if limit <= 0:
            return []
        return list(reversed(rows[-limit:]))

    def save_prediction(self, greenhouse_id: str, prediction: Dict[str, Any]) -> None:
        doc = dict(prediction)
        doc.setdefault("greenhouse_id", greenhouse_id)
        doc.setdefault("timestamp", datetime.now(timezone.utc))
        self._collections["predictions"].append(doc)

    def save_simulation_result(self, greenhouse_id: str, result: Dict[str, Any]) -> None:
        doc = dict(result)
        doc.setdefault("greenhouse_id", greenhouse_id)
        doc.setdefault("timestamp", datetime.now(timezone.utc))
        self._collections["simulation_results"].append(doc)
