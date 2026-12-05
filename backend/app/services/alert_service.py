"""Alert lifecycle manager with deduplication and automatic condition resolution."""

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from uuid import uuid4

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.schemas.alert import AlertItem, AlertSeverity
from backend.app.schemas.twin import ConnectionStatus


class AlertService:
    """Tracks active and historical alerts with (type, sensor) deduplication."""

    def __init__(self) -> None:
        self._alerts: List[AlertItem] = []

    def _find_active(self, alert_type: str, sensor: str) -> Optional[int]:
        for idx, item in enumerate(self._alerts):
            if item.status == "ACTIVE" and item.type == alert_type and item.sensor == sensor:
                return idx
        return None

    def raise_alert(
        self,
        alert_type: str,
        severity: AlertSeverity,
        sensor: str,
        description: str,
        now: Optional[datetime] = None,
    ) -> AlertItem:
        """Create an ACTIVE alert unless an identical (type, sensor) alert is already active."""
        existing_idx = self._find_active(alert_type, sensor)
        if existing_idx is not None:
            return self._alerts[existing_idx]

        ts = now or datetime.now(timezone.utc)
        alert = AlertItem(
            alert_id=f"ALT_{uuid4().hex[:8].upper()}",
            type=alert_type,
            severity=severity,
            sensor=sensor,
            description=description,
            created_at=ts,
            resolved_at=None,
            status="ACTIVE",
        )
        self._alerts.append(alert)
        logger.warning("Alert raised [%s/%s]: %s", alert_type, severity, description)
        return alert

    def resolve_alert_by_key(
        self,
        alert_type: str,
        sensor: str,
        now: Optional[datetime] = None,
    ) -> Optional[AlertItem]:
        """Auto-resolve an active alert when the monitored condition returns to nominal."""
        idx = self._find_active(alert_type, sensor)
        if idx is None:
            return None

        ts = now or datetime.now(timezone.utc)
        resolved = self._alerts[idx].model_copy(update={"status": "RESOLVED", "resolved_at": ts})
        self._alerts[idx] = resolved
        logger.info("Alert auto-resolved [%s/%s]: %s", alert_type, sensor, resolved.alert_id)
        return resolved

    def acknowledge_alert(self, alert_id: str, now: Optional[datetime] = None) -> Optional[AlertItem]:
        """Mark an alert as RESOLVED by operator acknowledgment."""
        ts = now or datetime.now(timezone.utc)
        for idx, item in enumerate(self._alerts):
            if item.alert_id == alert_id:
                resolved = item.model_copy(update={"status": "RESOLVED", "resolved_at": ts})
                self._alerts[idx] = resolved
                return resolved
        return None

    def evaluate_environmental_alerts(
        self,
        temperature: float,
        air_humidity: float,
        soil_moisture: float,
        now: Optional[datetime] = None,
    ) -> None:
        """Evaluate sensor thresholds and raise or auto-resolve corresponding alerts."""
        rules: List[Tuple[bool, bool, str, AlertSeverity, str, str]] = [
            (
                temperature > settings.TEMP_OPEN_THRESHOLD,
                temperature <= settings.TEMP_OPEN_THRESHOLD,
                "HIGH_TEMPERATURE",
                "WARNING",
                "DHT22_TEMP",
                f"Air temperature {temperature:.1f}°C exceeds {settings.TEMP_OPEN_THRESHOLD:.1f}°C threshold.",
            ),
            (
                air_humidity < settings.AIR_HUMIDITY_LOW_THRESHOLD,
                air_humidity >= settings.AIR_HUMIDITY_LOW_THRESHOLD,
                "LOW_AIR_HUMIDITY",
                "WARNING",
                "DHT22_HUM",
                f"Air humidity {air_humidity:.1f}% is below {settings.AIR_HUMIDITY_LOW_THRESHOLD:.1f}%.",
            ),
            (
                soil_moisture < settings.SOIL_DRY_THRESHOLD,
                soil_moisture >= settings.SOIL_DRY_THRESHOLD,
                "SOIL_DRY",
                "WARNING",
                "SOIL_MOISTURE",
                f"Soil moisture {soil_moisture:.1f}% is below {settings.SOIL_DRY_THRESHOLD:.1f}%.",
            ),
        ]

        for should_raise, should_resolve, alert_type, severity, sensor, desc in rules:
            if should_raise:
                self.raise_alert(alert_type, severity, sensor, desc, now=now)
            elif should_resolve:
                self.resolve_alert_by_key(alert_type, sensor, now=now)

    def evaluate_connection_alerts(
        self,
        connection_status: ConnectionStatus,
        now: Optional[datetime] = None,
    ) -> None:
        """Raise or resolve staleness/offline telemetry link alerts."""
        if connection_status == "ONLINE":
            self.resolve_alert_by_key("DEVICE_STALE", "TELEMETRY_LINK", now=now)
            self.resolve_alert_by_key("DEVICE_OFFLINE", "TELEMETRY_LINK", now=now)
        elif connection_status == "STALE":
            self.resolve_alert_by_key("DEVICE_OFFLINE", "TELEMETRY_LINK", now=now)
            self.raise_alert(
                "DEVICE_STALE",
                "WARNING",
                "TELEMETRY_LINK",
                f"Telemetry age exceeded {settings.STALE_AFTER_SECONDS}s stale threshold.",
                now=now,
            )
        elif connection_status == "OFFLINE":
            self.resolve_alert_by_key("DEVICE_STALE", "TELEMETRY_LINK", now=now)
            self.raise_alert(
                "DEVICE_OFFLINE",
                "CRITICAL",
                "TELEMETRY_LINK",
                f"Telemetry age exceeded {settings.OFFLINE_AFTER_SECONDS}s offline threshold.",
                now=now,
            )

    def raise_sensor_anomaly(
        self,
        sensor: str,
        description: str,
        now: Optional[datetime] = None,
    ) -> AlertItem:
        """Raise a SENSOR_ANOMALY alert when out-of-bounds sensor readings are detected."""
        return self.raise_alert("SENSOR_ANOMALY", "CRITICAL", sensor, description, now=now)

    def get_active_alerts(self) -> List[AlertItem]:
        """Return currently active alerts."""
        return [a for a in self._alerts if a.status == "ACTIVE"]

    def get_all_alerts(self) -> List[AlertItem]:
        """Return active and resolved alerts ordered newest first."""
        return list(reversed(self._alerts))

    def clear(self) -> None:
        """Reset alert store (used in tests)."""
        self._alerts.clear()
