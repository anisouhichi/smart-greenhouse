"""Reactive DigitalTwin state machine holding physical and requested states."""

from datetime import datetime, timezone
from typing import Dict, List, Optional

from backend.app.core.config import settings
from backend.app.schemas.ai import PredictionsPayload
from backend.app.schemas.alert import AlertItem
from backend.app.schemas.control import CommandAck, CommandPayload, OperatingMode
from backend.app.schemas.telemetry import NormalizedTelemetry
from backend.app.schemas.twin import ConnectionStatus, TwinState, VentilationState


class DigitalTwin:
    """In-memory authoritative state machine for a single greenhouse twin."""

    def __init__(self, greenhouse_id: str = settings.GREENHOUSE_ID) -> None:
        now = datetime.now(timezone.utc)
        self._state = TwinState(
            greenhouse_id=greenhouse_id,
            temperature=28.5,
            air_humidity=64.2,
            soil_moisture=55.0,
            light_intensity=850.0,
            ventilation=VentilationState(
                requested_angle=0,
                confirmed_angle=0,
                status="IDLE",
            ),
            mode="AUTOMATIC",
            connection_status="ONLINE",
            last_sync=now,
            active_alerts=[],
            predictions=None,
        )
        self._last_telemetry_at: Optional[datetime] = None
        self._last_command_at: Optional[datetime] = None
        self._pending_command: Optional[CommandPayload] = None
        self._last_expired_command_id: Optional[str] = None
        self._command_history: List[CommandPayload] = []
        self._processed_acks: Dict[str, CommandAck] = {}

    @property
    def state(self) -> TwinState:
        return self._state

    @property
    def mode(self) -> OperatingMode:
        return self._state.mode

    @property
    def last_telemetry_at(self) -> Optional[datetime]:
        return self._last_telemetry_at

    @property
    def last_command_at(self) -> Optional[datetime]:
        return self._last_command_at

    @property
    def pending_command(self) -> Optional[CommandPayload]:
        return self._pending_command

    @property
    def command_history(self) -> List[CommandPayload]:
        return list(self._command_history)

    def set_mode(self, mode: OperatingMode) -> OperatingMode:
        self._state = self._state.model_copy(update={"mode": mode})
        return mode

    def sync_alerts(self, active_alerts: List[AlertItem]) -> None:
        self._state = self._state.model_copy(update={"active_alerts": active_alerts})

    def set_predictions(self, predictions: Optional[PredictionsPayload]) -> None:
        self._state = self._state.model_copy(update={"predictions": predictions})

    def apply_telemetry(self, normalized: NormalizedTelemetry) -> TwinState:
        """Update physical sensor measurements and reconcile command status if echoed."""
        payload = normalized.payload
        self._last_telemetry_at = normalized.server_received_at

        vent = self._state.ventilation
        updated_vent = vent.model_copy(update={"confirmed_angle": payload.ventilation_angle})

        if (
            self._pending_command is not None
            and payload.last_command_id == self._pending_command.command_id
            and payload.ventilation_angle == self._pending_command.target_angle
        ):
            updated_vent = updated_vent.model_copy(update={"status": "ACKNOWLEDGED"})
            self._mark_history_status(self._pending_command.command_id, "ACKNOWLEDGED")
            self._pending_command = None

        self._state = self._state.model_copy(
            update={
                "temperature": payload.temperature,
                "air_humidity": payload.air_humidity,
                "soil_moisture": payload.soil_humidity,
                "light_intensity": payload.light_intensity,
                "ventilation": updated_vent,
                "connection_status": "ONLINE",
                "last_sync": normalized.effective_timestamp,
            }
        )
        return self._state

    def record_command_dispatched(self, command: CommandPayload) -> TwinState:
        """Record an outgoing command as PENDING until hardware ACK arrives."""
        self._pending_command = command
        self._last_command_at = command.created_at
        self._command_history.append(command)
        vent = self._state.ventilation.model_copy(
            update={
                "requested_angle": command.target_angle,
                "status": "PENDING",
            }
        )
        self._state = self._state.model_copy(update={"ventilation": vent})
        return self._state

    def apply_command_ack(self, ack: CommandAck) -> TwinState:
        """Idempotently apply hardware acknowledgment to confirmed twin state."""
        if ack.command_id in self._processed_acks:
            return self._state

        self._processed_acks[ack.command_id] = ack
        next_status = "ACKNOWLEDGED" if ack.status == "ACKNOWLEDGED" else "FAILED"
        vent = self._state.ventilation.model_copy(
            update={
                "confirmed_angle": ack.applied_angle,
                "status": next_status,
            }
        )
        if self._pending_command is not None and self._pending_command.command_id == ack.command_id:
            self._pending_command = None
        self._mark_history_status(ack.command_id, next_status)
        self._state = self._state.model_copy(update={"ventilation": vent, "last_sync": ack.acked_at})
        return self._state

    def check_staleness(self, now: Optional[datetime] = None) -> ConnectionStatus:
        """Evaluate telemetry age and pending command expiration against configured thresholds."""
        current_time = now or datetime.now(timezone.utc)

        if (
            self._pending_command is not None
            and self._pending_command.expires_at is not None
            and current_time > self._pending_command.expires_at
        ):
            expired_id = self._pending_command.command_id
            self._mark_history_status(expired_id, "EXPIRED")
            self._last_expired_command_id = expired_id
            self._pending_command = None
            vent = self._state.ventilation.model_copy(update={"status": "EXPIRED"})
            self._state = self._state.model_copy(update={"ventilation": vent})

        if self._last_telemetry_at is None:
            return self._state.connection_status

        age_seconds = (current_time - self._last_telemetry_at).total_seconds()
        if age_seconds > settings.OFFLINE_AFTER_SECONDS:
            conn: ConnectionStatus = "OFFLINE"
        elif age_seconds > settings.STALE_AFTER_SECONDS:
            conn = "STALE"
        else:
            conn = "ONLINE"

        if conn != self._state.connection_status:
            self._state = self._state.model_copy(update={"connection_status": conn})
        return conn

    def pop_expired_command_id(self) -> Optional[str]:
        """Return and clear the most recently expired pending command ID, if any."""
        expired_id = self._last_expired_command_id
        self._last_expired_command_id = None
        return expired_id

    def hydrate_from_repository(
        self,
        latest_reading: Optional[Dict[str, object]] = None,
        latest_command: Optional[Dict[str, object]] = None,
    ) -> None:
        """Restore twin physical and actuator state from persisted repository records on restart."""
        updates: Dict[str, object] = {}
        if latest_reading is not None:
            ts_raw = latest_reading.get("timestamp")
            if isinstance(ts_raw, datetime):
                ts = ts_raw if ts_raw.tzinfo else ts_raw.replace(tzinfo=timezone.utc)
            elif isinstance(ts_raw, str):
                ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            else:
                ts = datetime.now(timezone.utc)

            self._last_telemetry_at = ts
            updates.update(
                {
                    "temperature": float(latest_reading["temperature"]),  # type: ignore[arg-type]
                    "air_humidity": float(latest_reading["air_humidity"]),  # type: ignore[arg-type]
                    "soil_moisture": float(latest_reading["soil_humidity"]),  # type: ignore[arg-type]
                    "light_intensity": float(latest_reading["light_intensity"]),  # type: ignore[arg-type]
                    "last_sync": ts,
                }
            )
            confirmed_angle = int(latest_reading["ventilation_angle"])  # type: ignore[arg-type]
            vent = self._state.ventilation.model_copy(
                update={"confirmed_angle": confirmed_angle, "requested_angle": confirmed_angle}
            )
            updates["ventilation"] = vent

        if latest_command is not None:
            cmd_status = str(latest_command.get("status", "IDLE"))
            target_angle = int(latest_command.get("target_angle", 0))  # type: ignore[arg-type]
            applied = latest_command.get("applied_angle")
            base_vent = updates.get("ventilation", self._state.ventilation)
            if isinstance(base_vent, VentilationState):
                confirmed = int(applied) if applied is not None else base_vent.confirmed_angle  # type: ignore[arg-type]
                updates["ventilation"] = base_vent.model_copy(
                    update={
                        "requested_angle": target_angle,
                        "confirmed_angle": confirmed,
                        "status": cmd_status if cmd_status in ("IDLE", "PENDING", "ACKNOWLEDGED", "FAILED", "EXPIRED") else "IDLE",
                    }
                )
                if cmd_status == "PENDING":
                    cmd_ts_raw = latest_command.get("timestamp")
                    cmd_ts = (
                        cmd_ts_raw
                        if isinstance(cmd_ts_raw, datetime)
                        else datetime.fromisoformat(str(cmd_ts_raw).replace("Z", "+00:00"))
                    )
                    exp_raw = latest_command.get("expires_at")
                    exp_ts = (
                        exp_raw
                        if isinstance(exp_raw, datetime)
                        else (datetime.fromisoformat(str(exp_raw).replace("Z", "+00:00")) if exp_raw else None)
                    )
                    self._pending_command = CommandPayload(
                        command_id=str(latest_command["command_id"]),
                        type=str(latest_command.get("type", "SET_VENTILATION_ANGLE")),  # type: ignore[arg-type]
                        target_angle=target_angle,
                        created_at=cmd_ts,
                        expires_at=exp_ts,
                        status="PENDING",
                    )

        if updates:
            self._state = self._state.model_copy(update=updates)

    def create_detached_snapshot(self) -> TwinState:
        """Return a deep-copied detached snapshot locked to SIMULATION mode."""
        snapshot = self._state.model_copy(deep=True)
        return snapshot.model_copy(update={"mode": "SIMULATION"})

    def _mark_history_status(self, command_id: str, status: str) -> None:
        for idx, item in enumerate(self._command_history):
            if item.command_id == command_id:
                self._command_history[idx] = item.model_copy(update={"status": status})
                break
