"""Thermal hysteresis controller for autonomous greenhouse ventilation."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from backend.app.core.config import settings

VENT_OPEN_ANGLE = 90
VENT_CLOSED_ANGLE = 0


@dataclass(frozen=True)
class HysteresisDecision:
    """Result of evaluating thermal hysteresis and dwell guard."""

    should_actuate: bool
    target_angle: int
    reason: str


def evaluate_hysteresis(
    temperature: float,
    current_angle: int,
    last_transition_at: Optional[datetime] = None,
    now: Optional[datetime] = None,
) -> HysteresisDecision:
    """Compute target ventilation angle using deadband hysteresis and dwell-time anti-chatter."""
    current_time = now or datetime.now(timezone.utc)

    if temperature > settings.TEMP_OPEN_THRESHOLD:
        desired_angle = VENT_OPEN_ANGLE
        band_reason = f"temperature {temperature:.1f}°C > open threshold {settings.TEMP_OPEN_THRESHOLD:.1f}°C"
    elif temperature < settings.TEMP_CLOSE_THRESHOLD:
        desired_angle = VENT_CLOSED_ANGLE
        band_reason = f"temperature {temperature:.1f}°C < close threshold {settings.TEMP_CLOSE_THRESHOLD:.1f}°C"
    else:
        return HysteresisDecision(
            should_actuate=False,
            target_angle=current_angle,
            reason=(
                f"temperature {temperature:.1f}°C inside deadband "
                f"[{settings.TEMP_CLOSE_THRESHOLD:.1f}, {settings.TEMP_OPEN_THRESHOLD:.1f}]"
            ),
        )

    if desired_angle == current_angle:
        return HysteresisDecision(
            should_actuate=False,
            target_angle=current_angle,
            reason=f"actuator already at target {desired_angle}° ({band_reason})",
        )

    if last_transition_at is not None:
        elapsed = (current_time - last_transition_at).total_seconds()
        if elapsed < settings.MIN_COMMAND_INTERVAL_SECONDS:
            return HysteresisDecision(
                should_actuate=False,
                target_angle=current_angle,
                reason=(
                    f"dwell guard active ({elapsed:.1f}s < "
                    f"{settings.MIN_COMMAND_INTERVAL_SECONDS}s minimum interval)"
                ),
            )

    return HysteresisDecision(
        should_actuate=True,
        target_angle=desired_angle,
        reason=band_reason,
    )
