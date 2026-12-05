"""Unit tests for Phase 5 thermal hysteresis engine and dwell guard."""

from datetime import datetime, timedelta, timezone

from backend.app.control.hysteresis import VENT_CLOSED_ANGLE, VENT_OPEN_ANGLE, evaluate_hysteresis


def test_hysteresis_opens_above_threshold() -> None:
    decision = evaluate_hysteresis(temperature=38.0, current_angle=VENT_CLOSED_ANGLE)
    assert decision.should_actuate is True
    assert decision.target_angle == VENT_OPEN_ANGLE


def test_hysteresis_closes_below_threshold() -> None:
    decision = evaluate_hysteresis(temperature=25.0, current_angle=VENT_OPEN_ANGLE)
    assert decision.should_actuate is True
    assert decision.target_angle == VENT_CLOSED_ANGLE


def test_hysteresis_holds_inside_deadband() -> None:
    for temp in (28.0, 31.5, 35.0):
        for angle in (0, 90):
            decision = evaluate_hysteresis(temperature=temp, current_angle=angle)
            assert decision.should_actuate is False
            assert decision.target_angle == angle


def test_hysteresis_enforces_minimum_dwell_interval() -> None:
    now = datetime(2026, 12, 5, 12, 0, 20, tzinfo=timezone.utc)
    recent = now - timedelta(seconds=10)
    blocked = evaluate_hysteresis(temperature=38.0, current_angle=0, last_transition_at=recent, now=now)
    assert blocked.should_actuate is False
    assert "dwell guard" in blocked.reason

    expired = now - timedelta(seconds=16)
    allowed = evaluate_hysteresis(temperature=38.0, current_angle=0, last_transition_at=expired, now=now)
    assert allowed.should_actuate is True
    assert allowed.target_angle == 90
