"""Interfaces and shared in-memory base for DeviceTransport and TelemetryRepository."""

from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

from backend.app.core.logging import logger
from backend.app.schemas.alert import AlertItem
from backend.app.schemas.control import CommandAck, CommandPayload
from backend.app.schemas.telemetry import (
    DeviceStatus,
    NormalizedTelemetry,
    TelemetryPayload,
)
from backend.app.schemas.twin import TwinState

TelemetryCallback = Callable[[NormalizedTelemetry], Awaitable[None]]
AckCallback = Callable[[CommandAck], Awaitable[None]]

TIME_SERIES_COLLECTIONS = (
    "sensor_readings",
    "greenhouse_events",
    "control_history",
    "predictions",
    "simulation_results",
)


class DeviceTransport(ABC):
    """Abstract interface decoupling backend twin logic from edge transport."""

    @property
    @abstractmethod
    def mode_name(self) -> str:
        """Return canonical transport mode identifier ('mock', 'http', 'firebase')."""

    @abstractmethod
    async def start(self) -> None:
        """Initialize transport resources or background listeners."""

    @abstractmethod
    async def stop(self) -> None:
        """Gracefully close transport resources."""

    @abstractmethod
    async def ingest_telemetry(self, payload: TelemetryPayload) -> NormalizedTelemetry:
        """Accept validated telemetry, normalize timestamps, and notify listeners."""

    @abstractmethod
    async def get_latest_telemetry(self, greenhouse_id: str) -> Optional[NormalizedTelemetry]:
        """Return the most recent telemetry reading for a greenhouse, if any."""

    @abstractmethod
    async def get_telemetry_history(self, greenhouse_id: str, limit: int = 100) -> List[NormalizedTelemetry]:
        """Return recent normalized telemetry readings ordered oldest to newest."""

    @abstractmethod
    async def publish_status(self, status: DeviceStatus) -> None:
        """Record a device heartbeat/diagnostics update."""

    @abstractmethod
    async def get_latest_status(self, greenhouse_id: str) -> Optional[DeviceStatus]:
        """Return the most recent device status heartbeat."""

    @abstractmethod
    async def publish_command(self, greenhouse_id: str, command: CommandPayload) -> None:
        """Dispatch an actuator command (enforcing one outstanding command at a time)."""

    @abstractmethod
    async def get_pending_command(self, greenhouse_id: str) -> Optional[CommandPayload]:
        """Retrieve the currently pending command for a greenhouse, if any."""

    @abstractmethod
    async def submit_ack(self, greenhouse_id: str, ack: CommandAck) -> None:
        """Record a device acknowledgment for an active command."""

    @abstractmethod
    async def get_latest_ack(self, greenhouse_id: str) -> Optional[CommandAck]:
        """Return the most recent command acknowledgment."""

    @abstractmethod
    async def publish_twin_state(self, twin_state: TwinState, alerts: Optional[List[AlertItem]] = None) -> None:
        """Mirror authoritative twin state and alerts back to the transport if supported."""

    @abstractmethod
    def on_telemetry(self, callback: TelemetryCallback) -> None:
        """Register an async subscriber invoked whenever new telemetry arrives."""

    @abstractmethod
    def on_ack(self, callback: AckCallback) -> None:
        """Register an async subscriber invoked whenever a command acknowledgment arrives."""


class InMemoryDeviceTransport(DeviceTransport):
    """Shared in-memory state machine for MockTransport, HttpTransport, and Firebase local cache."""

    def __init__(self, max_history: int = 1000) -> None:
        self._max_history = max_history
        self._running = False
        self._telemetry: Dict[str, List[NormalizedTelemetry]] = defaultdict(list)
        self._statuses: Dict[str, DeviceStatus] = {}
        self._pending_commands: Dict[str, CommandPayload] = {}
        self._acks: Dict[str, CommandAck] = {}
        self._callbacks: List[TelemetryCallback] = []
        self._ack_callbacks: List[AckCallback] = []

    async def start(self) -> None:
        self._running = True
        logger.info("%s started", self.__class__.__name__)

    async def stop(self) -> None:
        self._running = False
        logger.info("%s stopped", self.__class__.__name__)

    @property
    def is_running(self) -> bool:
        return self._running

    async def ingest_telemetry(self, payload: TelemetryPayload) -> NormalizedTelemetry:
        normalized = NormalizedTelemetry.from_payload(payload)
        if not normalized.clock_synchronized:
            logger.warning(
                "Unsynchronized device clock for %s (%s); using server time %s",
                payload.greenhouse_id,
                normalized.device_timestamp.isoformat(),
                normalized.server_received_at.isoformat(),
            )

        history = self._telemetry[payload.greenhouse_id]
        history.append(normalized)
        if len(history) > self._max_history:
            del history[:-self._max_history]

        for callback in self._callbacks:
            await callback(normalized)

        return normalized

    async def get_latest_telemetry(self, greenhouse_id: str) -> Optional[NormalizedTelemetry]:
        history = self._telemetry.get(greenhouse_id)
        return history[-1] if history else None

    async def get_telemetry_history(self, greenhouse_id: str, limit: int = 100) -> List[NormalizedTelemetry]:
        history = self._telemetry.get(greenhouse_id, [])
        if limit <= 0:
            return []
        return list(history[-limit:])

    async def publish_status(self, status: DeviceStatus) -> None:
        self._statuses[status.greenhouse_id] = status

    async def get_latest_status(self, greenhouse_id: str) -> Optional[DeviceStatus]:
        return self._statuses.get(greenhouse_id)

    async def publish_command(self, greenhouse_id: str, command: CommandPayload) -> None:
        # Invariant: at most one outstanding PENDING/PROCESSING command at a time.
        existing = self._pending_commands.get(greenhouse_id)
        if existing is not None and existing.status in ("PENDING", "PROCESSING"):
            if existing.expires_at is not None and datetime.now(timezone.utc) > existing.expires_at:
                self._pending_commands[greenhouse_id] = existing.model_copy(update={"status": "EXPIRED"})
            else:
                raise RuntimeError(
                    f"Outstanding command {existing.command_id} already active for {greenhouse_id}"
                )
        self._pending_commands[greenhouse_id] = command

    def expire_pending_command(self, greenhouse_id: str, command_id: Optional[str] = None) -> None:
        """Mark an active pending command as EXPIRED so new commands can be dispatched."""
        existing = self._pending_commands.get(greenhouse_id)
        if existing is None:
            return
        if command_id is None or existing.command_id == command_id:
            self._pending_commands[greenhouse_id] = existing.model_copy(update={"status": "EXPIRED"})

    async def get_pending_command(self, greenhouse_id: str) -> Optional[CommandPayload]:
        cmd = self._pending_commands.get(greenhouse_id)
        if cmd is not None and cmd.status in ("PENDING", "PROCESSING"):
            if cmd.expires_at is not None and datetime.now(timezone.utc) > cmd.expires_at:
                self._pending_commands[greenhouse_id] = cmd.model_copy(update={"status": "EXPIRED"})
                return None
            return cmd
        return None

    async def submit_ack(self, greenhouse_id: str, ack: CommandAck) -> None:
        self._acks[greenhouse_id] = ack
        pending = self._pending_commands.get(greenhouse_id)
        if pending is not None and pending.command_id == ack.command_id:
            next_status = "ACKNOWLEDGED" if ack.status == "ACKNOWLEDGED" else "FAILED"
            self._pending_commands[greenhouse_id] = pending.model_copy(update={"status": next_status})

        for callback in self._ack_callbacks:
            await callback(ack)

    async def get_latest_ack(self, greenhouse_id: str) -> Optional[CommandAck]:
        return self._acks.get(greenhouse_id)

    async def publish_twin_state(self, twin_state: TwinState, alerts: Optional[List[AlertItem]] = None) -> None:
        return None

    def on_telemetry(self, callback: TelemetryCallback) -> None:
        self._callbacks.append(callback)

    def on_ack(self, callback: AckCallback) -> None:
        self._ack_callbacks.append(callback)


class TelemetryRepository(ABC):
    """Persistence contract for historical greenhouse telemetry, events, and AI logs."""

    @property
    @abstractmethod
    def backend_name(self) -> str:
        """Return active storage backend ('memory' or 'mongodb')."""

    @abstractmethod
    def connect(self) -> bool:
        """Initialize connection/indexes; return True if persistent backend is ready."""

    @abstractmethod
    def close(self) -> None:
        """Close underlying database clients."""

    @abstractmethod
    def save_reading(self, normalized: NormalizedTelemetry) -> None:
        """Persist a normalized sensor reading to `sensor_readings`."""

    @abstractmethod
    def get_readings(
        self,
        greenhouse_id: str,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Query chronological readings from `sensor_readings`."""

    @abstractmethod
    def save_event(
        self,
        greenhouse_id: str,
        event_type: str,
        payload: Dict[str, Any],
        timestamp: Optional[datetime] = None,
    ) -> None:
        """Persist a domain/alert event to `greenhouse_events`."""

    @abstractmethod
    def get_events(self, greenhouse_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Query recent domain events ordered newest first."""

    @abstractmethod
    def save_command(self, greenhouse_id: str, command: CommandPayload) -> None:
        """Persist an issued actuator command to `control_history`."""

    @abstractmethod
    def update_command_status(
        self,
        greenhouse_id: str,
        command_id: str,
        status: str,
        ack: Optional[CommandAck] = None,
    ) -> None:
        """Update command lifecycle status in `control_history`."""

    @abstractmethod
    def get_command_history(self, greenhouse_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Return command audit records ordered newest first."""

    @abstractmethod
    def save_prediction(self, greenhouse_id: str, prediction: Dict[str, Any]) -> None:
        """Persist forecast output to `predictions`."""

    @abstractmethod
    def save_simulation_result(self, greenhouse_id: str, result: Dict[str, Any]) -> None:
        """Persist detached simulation run to `simulation_results`."""
