"""ControlArbiter: sole authority permitted to issue physical actuator commands."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from uuid import uuid4

from backend.app.control.hysteresis import evaluate_hysteresis
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.database.interfaces import DeviceTransport
from backend.app.digital_twin.twin_state import DigitalTwin
from backend.app.schemas.control import CommandPayload
from backend.app.schemas.telemetry import NormalizedTelemetry
from backend.app.services.alert_service import AlertService


class SimulationIsolationError(PermissionError):
    """Raised when any physical actuation is attempted while in SIMULATION mode."""


class ControlArbiter:
    """Enforces operating modes, stale safety guards, hysteresis, and single-command invariant."""

    COMMAND_TTL_SECONDS = 60

    def __init__(
        self,
        twin: DigitalTwin,
        alerts: AlertService,
        transport: DeviceTransport,
    ) -> None:
        self._twin = twin
        self._alerts = alerts
        self._transport = transport

    async def process_telemetry(
        self,
        normalized: NormalizedTelemetry,
        now: Optional[datetime] = None,
    ) -> Optional[CommandPayload]:
        """Ingest normalized telemetry into twin, update alerts, and run automatic rules."""
        eval_time = now or normalized.server_received_at
        self._twin.apply_telemetry(normalized)
        self._alerts.evaluate_environmental_alerts(
            temperature=normalized.payload.temperature,
            air_humidity=normalized.payload.air_humidity,
            soil_moisture=normalized.payload.soil_humidity,
            now=eval_time,
        )
        self._alerts.evaluate_connection_alerts("ONLINE", now=eval_time)
        self._twin.sync_alerts(self._alerts.get_active_alerts())

        return await self.evaluate_automatic(now=eval_time)

    async def evaluate_automatic(self, now: Optional[datetime] = None) -> Optional[CommandPayload]:
        """Evaluate thermal hysteresis when AUTOMATIC, ONLINE, and no command is pending."""
        eval_time = now or datetime.now(timezone.utc)
        conn_status = self._twin.check_staleness(now=eval_time)
        expired_id = self._twin.pop_expired_command_id()
        if expired_id is not None and hasattr(self._transport, "expire_pending_command"):
            self._transport.expire_pending_command(self._twin.state.greenhouse_id, expired_id)
        self._alerts.evaluate_connection_alerts(conn_status, now=eval_time)
        self._twin.sync_alerts(self._alerts.get_active_alerts())

        if self._twin.mode != "AUTOMATIC":
            return None

        if conn_status != "ONLINE":
            logger.warning("Automatic control suppressed: connection_status=%s", conn_status)
            return None

        if self._twin.pending_command is not None:
            return None

        decision = evaluate_hysteresis(
            temperature=self._twin.state.temperature,
            current_angle=self._twin.state.ventilation.confirmed_angle,
            last_transition_at=self._twin.last_command_at,
            now=eval_time,
        )
        if not decision.should_actuate:
            return None

        logger.info("Automatic hysteresis triggered (%s) -> target_angle=%d°", decision.reason, decision.target_angle)
        return await self._dispatch_command(decision.target_angle, now=eval_time)

    async def dispatch_manual_command(
        self,
        target_angle: int,
        now: Optional[datetime] = None,
    ) -> CommandPayload:
        """Issue an operator command unless blocked by SIMULATION isolation or an active command."""
        if self._twin.mode == "SIMULATION":
            raise SimulationIsolationError(
                "SIMULATION MODE: Direct physical command creation is strictly prohibited."
            )

        if self._twin.mode == "AUTOMATIC":
            # Operator override automatically transitions arbiter out of AUTOMATIC.
            self._twin.set_mode("MANUAL")

        if self._twin.pending_command is not None:
            raise RuntimeError(
                f"Outstanding command {self._twin.pending_command.command_id} awaiting acknowledgment."
            )

        return await self._dispatch_command(target_angle, now=now)

    def run_simulation_scenario(
        self,
        temperature_override: Optional[float] = None,
        humidity_override: Optional[float] = None,
        solar_radiation_factor: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Evaluate scenario on a deep-copied detached twin; structurally cannot touch transport."""
        detached = self._twin.create_detached_snapshot()
        sim_temp = temperature_override if temperature_override is not None else detached.temperature
        sim_hum = humidity_override if humidity_override is not None else detached.air_humidity
        sim_light = (
            detached.light_intensity * solar_radiation_factor
            if solar_radiation_factor is not None
            else detached.light_intensity
        )

        decision = evaluate_hysteresis(
            temperature=sim_temp,
            current_angle=detached.ventilation.confirmed_angle,
            last_transition_at=None,
        )
        simulated_angle = decision.target_angle if decision.should_actuate else detached.ventilation.confirmed_angle
        simulated_state = detached.model_copy(
            update={
                "temperature": sim_temp,
                "air_humidity": sim_hum,
                "light_intensity": sim_light,
                "ventilation": detached.ventilation.model_copy(
                    update={"requested_angle": simulated_angle, "confirmed_angle": simulated_angle}
                ),
            }
        )

        return {
            "status": "APPLIED_TO_SANDBOX",
            "simulated_state": simulated_state.model_dump(mode="json"),
            "hysteresis_decision": {
                "would_actuate": decision.should_actuate,
                "target_angle": simulated_angle,
                "reason": decision.reason,
            },
            "warning": "Real actuators are completely isolated. No physical commands dispatched.",
        }

    async def _dispatch_command(
        self,
        target_angle: int,
        now: Optional[datetime] = None,
    ) -> CommandPayload:
        ts = now or datetime.now(timezone.utc)
        cmd = CommandPayload(
            command_id=f"CMD_{int(ts.timestamp())}_{uuid4().hex[:4].upper()}",
            type="SET_VENTILATION_ANGLE",
            target_angle=target_angle,
            created_at=ts,
            expires_at=ts + timedelta(seconds=self.COMMAND_TTL_SECONDS),
            status="PENDING",
        )
        self._twin.record_command_dispatched(cmd)
        await self._transport.publish_command(self._twin.state.greenhouse_id, cmd)

        # Reconcile immediately if transport auto-acknowledged (e.g., MockTransport(auto_ack=True)).
        latest_ack = await self._transport.get_latest_ack(self._twin.state.greenhouse_id)
        if latest_ack is not None and latest_ack.command_id == cmd.command_id:
            self._twin.apply_command_ack(latest_ack)

        return cmd
