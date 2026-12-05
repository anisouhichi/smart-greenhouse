"""Greenhouse application service wiring DigitalTwin, AlertService, ControlArbiter, Transport, and Repository."""

from datetime import datetime, timezone
from typing import Optional

from backend.app.control.arbiter import ControlArbiter
from backend.app.core.config import settings
from backend.app.database.interfaces import DeviceTransport, TelemetryRepository
from backend.app.database.mongo import get_repository
from backend.app.schemas.control import CommandAck
from backend.app.schemas.telemetry import NormalizedTelemetry
from backend.app.digital_twin.twin_state import DigitalTwin
from backend.app.services.alert_service import AlertService
from backend.app.services.transport_service import get_device_transport


class GreenhouseService:
    """Process-level coordinator connecting transport events, persistence, DigitalTwin, and ControlArbiter."""

    def __init__(
        self,
        transport: Optional[DeviceTransport] = None,
        repository: Optional[TelemetryRepository] = None,
    ) -> None:
        self.transport: DeviceTransport = transport or get_device_transport()
        self.repository: TelemetryRepository = repository or get_repository()
        self.twin = DigitalTwin(greenhouse_id=settings.GREENHOUSE_ID)
        recent_readings = self.repository.get_readings(self.twin.state.greenhouse_id, limit=1)
        recent_commands = self.repository.get_command_history(self.twin.state.greenhouse_id, limit=1)
        self.twin.hydrate_from_repository(
            latest_reading=recent_readings[-1] if recent_readings else None,
            latest_command=recent_commands[0] if recent_commands else None,
        )
        self.alerts = AlertService()
        self.arbiter = ControlArbiter(twin=self.twin, alerts=self.alerts, transport=self.transport)

        async def _on_telemetry(normalized: NormalizedTelemetry) -> None:
            if normalized.payload.greenhouse_id != self.twin.state.greenhouse_id:
                return
            self.repository.save_reading(normalized)
            cmd = await self.arbiter.process_telemetry(normalized)
            if cmd is not None:
                self.repository.save_command(self.twin.state.greenhouse_id, cmd)
            # Refresh AI forecast on twin only when trained model + sufficient samples exist
            from backend.app.api.v1.endpoints.ai import get_predictor

            readings = self.repository.get_readings(self.twin.state.greenhouse_id, limit=24)
            pred, _ = get_predictor().predict(readings)
            self.twin.set_predictions(pred)
            await self.transport.publish_twin_state(self.twin.state, self.alerts.get_all_alerts())

        async def _on_ack(ack: CommandAck) -> None:
            self.twin.apply_command_ack(ack)
            next_status = "ACKNOWLEDGED" if ack.status == "ACKNOWLEDGED" else "FAILED"
            self.repository.update_command_status(
                self.twin.state.greenhouse_id, ack.command_id, next_status, ack=ack
            )
            await self.transport.publish_twin_state(self.twin.state, self.alerts.get_all_alerts())

        self.transport.on_telemetry(_on_telemetry)
        self.transport.on_ack(_on_ack)

    async def refresh_liveness(self, now: Optional[datetime] = None) -> None:
        """Check staleness/offline transitions and expired pending commands on read."""
        eval_time = now or datetime.now(timezone.utc)
        conn = self.twin.check_staleness(now=eval_time)
        expired_id = self.twin.pop_expired_command_id()
        if expired_id is not None:
            self.repository.update_command_status(self.twin.state.greenhouse_id, expired_id, "EXPIRED")
            if hasattr(self.transport, "expire_pending_command"):
                self.transport.expire_pending_command(self.twin.state.greenhouse_id, expired_id)
        self.alerts.evaluate_connection_alerts(conn, now=eval_time)
        self.twin.sync_alerts(self.alerts.get_active_alerts())

    async def process_ack(self, ack: CommandAck) -> None:
        """Forward a device acknowledgment to transport (which notifies twin & repository)."""
        await self.transport.submit_ack(self.twin.state.greenhouse_id, ack)

    async def dispatch_manual_command(self, target_angle: int) -> object:
        """Issue manual command via arbiter, persist it, and mirror twin state."""
        cmd = await self.arbiter.dispatch_manual_command(target_angle)
        self.repository.save_command(self.twin.state.greenhouse_id, cmd)
        await self.transport.publish_twin_state(self.twin.state, self.alerts.get_all_alerts())
        return cmd


_service_instance: Optional[GreenhouseService] = None


def get_greenhouse_service() -> GreenhouseService:
    """Return the active GreenhouseService singleton, rebuilding if transport/repo changed."""
    global _service_instance
    active_transport = get_device_transport()
    active_repo = get_repository()
    if (
        _service_instance is None
        or _service_instance.transport is not active_transport
        or _service_instance.repository is not active_repo
    ):
        _service_instance = GreenhouseService(transport=active_transport, repository=active_repo)
    return _service_instance


def reset_greenhouse_service(service: Optional[GreenhouseService] = None) -> None:
    """Reset or inject a custom GreenhouseService (for isolated tests)."""
    global _service_instance
    _service_instance = service
