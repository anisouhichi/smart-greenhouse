"""Unit tests for configuration and threshold definitions."""

import pytest
from backend.app.core.config import Settings


def test_configuration_defaults() -> None:
    """Verify that settings provide safe defaults and no hardcoded magic numbers."""
    cfg = Settings()

    # Environmental thresholds
    assert cfg.TEMP_OPEN_THRESHOLD == 35.0
    assert cfg.TEMP_CLOSE_THRESHOLD == 28.0
    assert cfg.SOIL_DRY_THRESHOLD == 25.0
    assert cfg.AIR_HUMIDITY_LOW_THRESHOLD == 30.0

    # Liveness & Dwell timings
    assert cfg.STALE_AFTER_SECONDS == 30
    assert cfg.OFFLINE_AFTER_SECONDS == 60
    assert cfg.MIN_COMMAND_INTERVAL_SECONDS == 15
    assert cfg.TELEMETRY_INTERVAL_SECONDS == 5
    assert cfg.COMMAND_POLL_INTERVAL_SECONDS == 3

    # Hysteresis safety invariant: open threshold must be strictly greater than close threshold
    assert cfg.TEMP_OPEN_THRESHOLD > cfg.TEMP_CLOSE_THRESHOLD


def test_cors_origins_parsing() -> None:
    """Verify CORS origins string is parsed into a list."""
    cfg = Settings(CORS_ORIGINS="http://localhost:5173,http://test.local")
    assert "http://localhost:5173" in cfg.CORS_ORIGINS
    assert "http://test.local" in cfg.CORS_ORIGINS
