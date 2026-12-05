"""DeviceTransport service factory and HttpTransport implementation."""

from pathlib import Path
from typing import Optional

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.database.firebase_adapter import HAS_FIREBASE_ADMIN, FirebaseTransport
from backend.app.database.interfaces import DeviceTransport, InMemoryDeviceTransport
from backend.app.database.mock_adapter import MockTransport


class HttpTransport(InMemoryDeviceTransport):
    """Transport backed by direct HTTP ingestion (/api/v1/sensors/data) for tests and simulators."""

    @property
    def mode_name(self) -> str:
        return "http"


_transport_instance: Optional[DeviceTransport] = None


def create_device_transport(mode: Optional[str] = None) -> DeviceTransport:
    """Instantiate the configured DeviceTransport with safe zero-credential fallback."""
    selected = (mode or settings.DEVICE_TRANSPORT_MODE).lower()
    if selected == "http":
        return HttpTransport()
    if selected == "firebase":
        has_creds = bool(settings.FIREBASE_DATABASE_URL) and Path(settings.FIREBASE_CREDENTIALS_PATH).is_file()
        if HAS_FIREBASE_ADMIN and has_creds:
            return FirebaseTransport(
                greenhouse_id=settings.GREENHOUSE_ID,
                database_url=settings.FIREBASE_DATABASE_URL,
                credentials_path=settings.FIREBASE_CREDENTIALS_PATH,
            )
        logger.warning(
            "DEVICE_TRANSPORT_MODE='firebase' requested without valid credentials/SDK; "
            "falling back cleanly to MockTransport."
        )
        return MockTransport()
    return MockTransport()


def get_device_transport() -> DeviceTransport:
    """Return the process-wide DeviceTransport singleton."""
    global _transport_instance
    if _transport_instance is None:
        _transport_instance = create_device_transport()
    return _transport_instance


def set_device_transport(transport: Optional[DeviceTransport]) -> None:
    """Override or reset the active DeviceTransport singleton (used in tests)."""
    global _transport_instance
    _transport_instance = transport
