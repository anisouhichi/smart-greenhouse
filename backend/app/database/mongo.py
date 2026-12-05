"""PyMongo repository adapter with compound indexing and zero-credential fallback."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.database.interfaces import TIME_SERIES_COLLECTIONS, TelemetryRepository
from backend.app.database.mock_adapter import InMemoryRepository
from backend.app.schemas.control import CommandAck, CommandPayload
from backend.app.schemas.telemetry import NormalizedTelemetry

try:
    from pymongo import ASCENDING, DESCENDING, MongoClient
    from pymongo.errors import PyMongoError
    HAS_PYMONGO = True
except (ImportError, Exception):  # pragma: no cover - environment dependent
    HAS_PYMONGO = False
    MongoClient = None  # type: ignore[assignment]
    PyMongoError = Exception  # type: ignore[assignment,misc]
    ASCENDING = 1
    DESCENDING = -1


class MongoRepository(TelemetryRepository):
    """MongoDB time-series persistence adapter using compound (greenhouse_id, timestamp) indexes."""

    def __init__(
        self,
        mongo_url: str = settings.MONGODB_URL,
        db_name: str = settings.MONGODB_DB_NAME,
        client: Optional[Any] = None,
    ) -> None:
        self._mongo_url = mongo_url
        self._db_name = db_name
        self._client: Optional[Any] = client
        self._db: Optional[Any] = client[db_name] if client is not None else None

    @property
    def backend_name(self) -> str:
        return "mongodb"

    def connect(self) -> bool:
        """Connect to MongoDB, verify liveness, and ensure compound time-series indexes."""
        if not HAS_PYMONGO and self._client is None:
            logger.warning("pymongo package unavailable; MongoRepository cannot connect.")
            return False

        try:
            if self._client is None:
                self._client = MongoClient(self._mongo_url, serverSelectionTimeoutMS=2000)
            self._client.admin.command("ping")
            self._db = self._client[self._db_name]
            self.ensure_indexes()
            logger.info("Connected to MongoDB '%s' with compound indexes.", self._db_name)
            return True
        except Exception as exc:
            logger.warning("MongoDB connection failed (%s); falling back to memory.", exc)
            self.close()
            return False

    def ensure_indexes(self) -> None:
        """Create compound (greenhouse_id, timestamp) indexes on all 5 time-series collections."""
        if self._db is None:
            return
        for name in TIME_SERIES_COLLECTIONS:
            self._db[name].create_index(
                [("greenhouse_id", ASCENDING), ("timestamp", DESCENDING)],
                name="idx_greenhouse_timestamp",
                background=True,
            )

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
        self._client = None
        self._db = None

    def _collection(self, name: str) -> Any:
        if self._db is None:
            raise RuntimeError("MongoRepository is not connected.")
        return self._db[name]

    def save_reading(self, normalized: NormalizedTelemetry) -> None:
        p = normalized.payload
        self._collection("sensor_readings").insert_one(
            {
                "greenhouse_id": p.greenhouse_id,
                "timestamp": normalized.effective_timestamp,
                "device_timestamp": normalized.device_timestamp,
                "server_received_at": normalized.server_received_at,
                "clock_synchronized": normalized.clock_synchronized,
                "temperature": p.temperature,
                "air_humidity": p.air_humidity,
                "soil_humidity": p.soil_humidity,
                "light_intensity": p.light_intensity,
                "ventilation_angle": p.ventilation_angle,
                "last_command_id": p.last_command_id,
            }
        )

    def get_readings(
        self,
        greenhouse_id: str,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        if limit <= 0:
            return []
        query: Dict[str, Any] = {"greenhouse_id": greenhouse_id}
        if since is not None:
            query["timestamp"] = {"$gte": since}
        cursor = (
            self._collection("sensor_readings")
            .find(query, {"_id": 0})
            .sort("timestamp", DESCENDING)
            .limit(limit)
        )
        return list(reversed(list(cursor)))

    def save_event(
        self,
        greenhouse_id: str,
        event_type: str,
        payload: Dict[str, Any],
        timestamp: Optional[datetime] = None,
    ) -> None:
        self._collection("greenhouse_events").insert_one(
            {
                "greenhouse_id": greenhouse_id,
                "event_type": event_type,
                "timestamp": timestamp or datetime.now(timezone.utc),
                "payload": dict(payload),
            }
        )

    def get_events(self, greenhouse_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        if limit <= 0:
            return []
        cursor = (
            self._collection("greenhouse_events")
            .find({"greenhouse_id": greenhouse_id}, {"_id": 0})
            .sort("timestamp", DESCENDING)
            .limit(limit)
        )
        return list(cursor)

    def save_command(self, greenhouse_id: str, command: CommandPayload) -> None:
        self._collection("control_history").insert_one(
            {
                "greenhouse_id": greenhouse_id,
                "command_id": command.command_id,
                "type": command.type,
                "target_angle": command.target_angle,
                "status": command.status,
                "timestamp": command.created_at,
                "expires_at": command.expires_at,
                "applied_angle": None,
                "acked_at": None,
            }
        )

    def update_command_status(
        self,
        greenhouse_id: str,
        command_id: str,
        status: str,
        ack: Optional[CommandAck] = None,
    ) -> None:
        update_fields: Dict[str, Any] = {"status": status}
        if ack is not None:
            update_fields["applied_angle"] = ack.applied_angle
            update_fields["acked_at"] = ack.acked_at
        self._collection("control_history").update_one(
            {"greenhouse_id": greenhouse_id, "command_id": command_id},
            {"$set": update_fields},
        )

    def get_command_history(self, greenhouse_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        if limit <= 0:
            return []
        cursor = (
            self._collection("control_history")
            .find({"greenhouse_id": greenhouse_id}, {"_id": 0})
            .sort("timestamp", DESCENDING)
            .limit(limit)
        )
        return list(cursor)

    def save_prediction(self, greenhouse_id: str, prediction: Dict[str, Any]) -> None:
        doc = dict(prediction)
        doc.setdefault("greenhouse_id", greenhouse_id)
        doc.setdefault("timestamp", datetime.now(timezone.utc))
        self._collection("predictions").insert_one(doc)

    def save_simulation_result(self, greenhouse_id: str, result: Dict[str, Any]) -> None:
        doc = dict(result)
        doc.setdefault("greenhouse_id", greenhouse_id)
        doc.setdefault("timestamp", datetime.now(timezone.utc))
        self._collection("simulation_results").insert_one(doc)


_repository_instance: Optional[TelemetryRepository] = None


def create_repository(prefer_mongo: bool = True) -> TelemetryRepository:
    """Instantiate MongoRepository when reachable, falling back safely to InMemoryRepository."""
    if prefer_mongo and settings.MONGODB_URL:
        mongo = MongoRepository()
        if mongo.connect():
            return mongo
    mem = InMemoryRepository()
    mem.connect()
    return mem


def get_repository() -> TelemetryRepository:
    """Return process-wide TelemetryRepository singleton."""
    global _repository_instance
    if _repository_instance is None:
        _repository_instance = create_repository()
    return _repository_instance


def set_repository(repo: Optional[TelemetryRepository]) -> None:
    """Override or reset active repository singleton (used in tests)."""
    global _repository_instance
    _repository_instance = repo
