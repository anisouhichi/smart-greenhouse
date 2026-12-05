"""Firebase Admin SDK RTDB listener and publisher with event deduplication."""

import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.database.interfaces import InMemoryDeviceTransport
from backend.app.schemas.alert import AlertItem
from backend.app.schemas.control import CommandAck, CommandPayload
from backend.app.schemas.telemetry import NormalizedTelemetry, TelemetryPayload
from backend.app.schemas.twin import TwinState

try:
    import firebase_admin
    from firebase_admin import credentials, db as firebase_db
    HAS_FIREBASE_ADMIN = True
except (ImportError, Exception):  # pragma: no cover - environment dependent
    HAS_FIREBASE_ADMIN = False
    firebase_admin = None  # type: ignore[assignment]
    credentials = None  # type: ignore[assignment]
    firebase_db = None  # type: ignore[assignment]


class EventDeduplicator:
    """Suppresses duplicate RTDB stream events caused by listener reconnects or retries."""

    def __init__(self, max_ack_cache: int = 512) -> None:
        self._last_telemetry: Dict[str, Tuple[str, str]] = {}
        self._seen_acks: Set[Tuple[str, str]] = set()
        self._max_ack_cache = max_ack_cache

    @staticmethod
    def _payload_digest(raw: Dict[str, Any]) -> str:
        canonical = json.dumps(raw, sort_keys=True, default=str)
        return hashlib.md5(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _normalize_timestamp(raw_ts: Any) -> str:
        text = str(raw_ts or "")
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat()
        except ValueError:
            return text

    def is_duplicate_telemetry(self, greenhouse_id: str, raw: Dict[str, Any]) -> bool:
        ts = self._normalize_timestamp(raw.get("timestamp", ""))
        canonical_raw = dict(raw)
        canonical_raw["timestamp"] = ts
        digest = self._payload_digest(canonical_raw)
        prev = self._last_telemetry.get(greenhouse_id)
        if prev is not None and (prev[0] == ts or prev[1] == digest):
            return True
        self._last_telemetry[greenhouse_id] = (ts, digest)
        return False

    def is_duplicate_ack(self, ack: CommandAck) -> bool:
        key = (ack.command_id, ack.status)
        if key in self._seen_acks:
            return True
        if len(self._seen_acks) >= self._max_ack_cache:
            self._seen_acks.clear()
        self._seen_acks.add(key)
        return False


class FirebaseTransport(InMemoryDeviceTransport):
    """Firebase RTDB transport using Admin SDK streams and single-writer path isolation."""

    def __init__(
        self,
        greenhouse_id: str = settings.GREENHOUSE_ID,
        database_url: str = settings.FIREBASE_DATABASE_URL,
        credentials_path: str = settings.FIREBASE_CREDENTIALS_PATH,
        db_module: Optional[Any] = None,
    ) -> None:
        super().__init__()
        self._greenhouse_id = greenhouse_id
        self._database_url = database_url
        self._credentials_path = credentials_path
        self._db = db_module
        self._dedup = EventDeduplicator()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._telemetry_stream: Optional[Any] = None
        self._ack_stream: Optional[Any] = None

    @property
    def mode_name(self) -> str:
        return "firebase"

    def _base_path(self, greenhouse_id: str) -> str:
        return f"/greenhouses/{greenhouse_id}"

    async def start(self) -> None:
        await super().start()
        self._loop = asyncio.get_running_loop()

        if self._db is None:
            if not HAS_FIREBASE_ADMIN:
                raise RuntimeError("firebase-admin package is not available.")
            if not self._database_url or not Path(self._credentials_path).is_file():
                raise RuntimeError("Firebase URL or service account credentials file is missing.")
            if not firebase_admin._apps:
                cred = credentials.Certificate(self._credentials_path)
                firebase_admin.initialize_app(cred, {"databaseURL": self._database_url})
            self._db = firebase_db

        self._telemetry_stream = self._db.reference(
            f"{self._base_path(self._greenhouse_id)}/device/telemetry"
        ).listen(self._on_telemetry_event)
        self._ack_stream = self._db.reference(
            f"{self._base_path(self._greenhouse_id)}/commands/ack"
        ).listen(self._on_ack_event)
        logger.info("Firebase RTDB listeners attached for %s", self._greenhouse_id)

    async def stop(self) -> None:
        for stream in (self._telemetry_stream, self._ack_stream):
            if stream is not None and hasattr(stream, "close"):
                stream.close()
        self._telemetry_stream = None
        self._ack_stream = None
        await super().stop()

    def _on_telemetry_event(self, event: Any) -> None:
        data = getattr(event, "data", None)
        if not isinstance(data, dict) or self._loop is None:
            return
        asyncio.run_coroutine_threadsafe(self.handle_rtdb_telemetry(data), self._loop)

    def _on_ack_event(self, event: Any) -> None:
        data = getattr(event, "data", None)
        if not isinstance(data, dict) or self._loop is None:
            return
        asyncio.run_coroutine_threadsafe(self.handle_rtdb_ack(data), self._loop)

    async def handle_rtdb_telemetry(self, raw: Dict[str, Any]) -> Optional[NormalizedTelemetry]:
        """Validate, deduplicate, and ingest a raw telemetry snapshot from Firebase RTDB."""
        payload = TelemetryPayload(**raw)
        if self._dedup.is_duplicate_telemetry(payload.greenhouse_id, raw):
            logger.debug("Duplicate Firebase telemetry suppressed for %s", payload.greenhouse_id)
            return None
        return await self.ingest_telemetry(payload)

    async def handle_rtdb_ack(self, raw: Dict[str, Any]) -> Optional[CommandAck]:
        """Validate, deduplicate, and apply a command acknowledgment from Firebase RTDB."""
        ack = CommandAck(**raw)
        if self._dedup.is_duplicate_ack(ack):
            logger.debug("Duplicate Firebase ACK suppressed for %s", ack.command_id)
            return None
        await self.submit_ack(self._greenhouse_id, ack)
        return ack

    async def publish_command(self, greenhouse_id: str, command: CommandPayload) -> None:
        await super().publish_command(greenhouse_id, command)
        if self._db is not None:
            self._db.reference(f"{self._base_path(greenhouse_id)}/commands/current").set(
                command.model_dump(mode="json")
            )

    async def publish_twin_state(
        self,
        twin_state: TwinState,
        alerts: Optional[List[AlertItem]] = None,
    ) -> None:
        """Mirror backend-owned twin/state and twin/alerts nodes into Firebase RTDB."""
        if self._db is None:
            return
        base = self._base_path(twin_state.greenhouse_id)
        self._db.reference(f"{base}/twin/state").set(twin_state.model_dump(mode="json"))
        if alerts is not None:
            self._db.reference(f"{base}/twin/alerts").set(
                {a.alert_id: a.model_dump(mode="json") for a in alerts}
            )
