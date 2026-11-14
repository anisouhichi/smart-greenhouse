"""Configuration module for Smart Greenhouse Digital Twin Backend.

Loads environment variables using Pydantic Settings, enforces typing,
and provides sensible defaults for development and testing.
All thresholds and timings live here: NO MAGIC NUMBERS in application logic.
"""

from typing import List, Literal
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for application lifecycle, thresholds, and integrations."""

    # Application Metadata
    APP_NAME: str = "Smart Greenhouse Digital Twin API"
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "testing", "staging", "production"] = "development"
    DEBUG: bool = True
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Server Bindings
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Greenhouse Identity
    GREENHOUSE_ID: str = "GH_001"
    GREENHOUSE_NAME: str = "Smart Greenhouse Lab 01"

    # Device Transport Mode (mock for unit tests / local offline, http for direct REST, firebase for live Wokwi)
    DEVICE_TRANSPORT_MODE: Literal["mock", "http", "firebase"] = "mock"

    # Thermal & Environmental Thresholds (°C, %RH, Lux)
    TEMP_OPEN_THRESHOLD: float = Field(
        default=35.0,
        description="Ventilation opens fully (90°) when temperature exceeds this threshold (°C)",
    )
    TEMP_CLOSE_THRESHOLD: float = Field(
        default=28.0,
        description="Ventilation closes fully (0°) when temperature falls below this threshold (°C)",
    )
    SOIL_DRY_THRESHOLD: float = Field(
        default=25.0,
        description="Alert raised when soil moisture drops below this threshold (%)",
    )
    AIR_HUMIDITY_LOW_THRESHOLD: float = Field(
        default=30.0,
        description="Alert raised when air humidity drops below this threshold (%)",
    )

    # Sensor Sanity Plausibility Boundaries (Values outside trigger SENSOR_ANOMALY alert)
    TEMP_MIN: float = -20.0
    TEMP_MAX: float = 70.0
    HUMIDITY_MIN: float = 0.0
    HUMIDITY_MAX: float = 100.0
    SOIL_MOISTURE_MIN: float = 0.0
    SOIL_MOISTURE_MAX: float = 100.0
    LIGHT_MIN: float = 0.0
    LIGHT_MAX: float = 100000.0

    # Liveness & Dwell Timings (seconds)
    STALE_AFTER_SECONDS: int = Field(
        default=30,
        description="Duration without telemetry before twin transitions to STALE and suppresses auto control",
    )
    OFFLINE_AFTER_SECONDS: int = Field(
        default=60,
        description="Duration without heartbeat before device is considered OFFLINE",
    )
    MIN_COMMAND_INTERVAL_SECONDS: int = Field(
        default=15,
        description="Minimum dwell time between successive actuator state changes to prevent chatter",
    )
    TELEMETRY_INTERVAL_SECONDS: int = 5
    COMMAND_POLL_INTERVAL_SECONDS: int = 3

    # Firebase Realtime Database
    FIREBASE_DATABASE_URL: str = ""
    FIREBASE_CREDENTIALS_PATH: str = "firebase/serviceAccountKey.json"

    # MongoDB Time-Series Persistence
    MONGODB_URL: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "smart_greenhouse"

    # CORS Allowed Origins
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: object) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return [str(i) for i in v]
        return ["http://localhost:5173", "http://127.0.0.1:5173"]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
