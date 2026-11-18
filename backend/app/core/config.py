"""Configuration module for Smart Greenhouse Digital Twin Backend.

Loads environment variables, enforces typing, and provides sensible defaults
for development and testing.
All thresholds and timings live here: NO MAGIC NUMBERS in application logic.
"""

import os
from typing import List, Literal
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if present
load_dotenv()

try:
    from pydantic import Field, field_validator
    from pydantic_settings import BaseSettings, SettingsConfigDict
    HAS_PYDANTIC = True
except (ImportError, Exception):
    HAS_PYDANTIC = False


if HAS_PYDANTIC:
    class Settings(BaseSettings):
        """Central configuration using Pydantic Settings."""

        APP_NAME: str = "Smart Greenhouse Digital Twin API"
        APP_VERSION: str = "0.1.0"
        APP_ENV: Literal["development", "testing", "staging", "production"] = "development"
        DEBUG: bool = True
        LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

        HOST: str = "0.0.0.0"
        PORT: int = 8000

        GREENHOUSE_ID: str = "GH_001"
        GREENHOUSE_NAME: str = "Smart Greenhouse Lab 01"

        DEVICE_TRANSPORT_MODE: Literal["mock", "http", "firebase"] = "mock"

        TEMP_OPEN_THRESHOLD: float = Field(default=35.0, description="Ventilation opens fully (> this °C)")
        TEMP_CLOSE_THRESHOLD: float = Field(default=28.0, description="Ventilation closes fully (< this °C)")
        SOIL_DRY_THRESHOLD: float = Field(default=25.0, description="Alert if soil moisture < this (%)")
        AIR_HUMIDITY_LOW_THRESHOLD: float = Field(default=30.0, description="Alert if humidity < this (%)")

        TEMP_MIN: float = -20.0
        TEMP_MAX: float = 70.0
        HUMIDITY_MIN: float = 0.0
        HUMIDITY_MAX: float = 100.0
        SOIL_MOISTURE_MIN: float = 0.0
        SOIL_MOISTURE_MAX: float = 100.0
        LIGHT_MIN: float = 0.0
        LIGHT_MAX: float = 100000.0

        STALE_AFTER_SECONDS: int = 30
        OFFLINE_AFTER_SECONDS: int = 60
        MIN_COMMAND_INTERVAL_SECONDS: int = 15
        TELEMETRY_INTERVAL_SECONDS: int = 5
        COMMAND_POLL_INTERVAL_SECONDS: int = 3

        FIREBASE_DATABASE_URL: str = ""
        FIREBASE_CREDENTIALS_PATH: str = "firebase/serviceAccountKey.json"

        MONGODB_URL: str = "mongodb://localhost:27017"
        MONGODB_DB_NAME: str = "smart_greenhouse"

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

else:
    class Settings:
        """Pure Python fallback settings when binary Pydantic extensions are blocked by OS policy."""

        def __init__(self, **kwargs: object):
            self.APP_NAME: str = str(kwargs.get("APP_NAME", os.getenv("APP_NAME", "Smart Greenhouse Digital Twin API")))
            self.APP_VERSION: str = str(kwargs.get("APP_VERSION", os.getenv("APP_VERSION", "0.1.0")))
            self.APP_ENV: str = str(kwargs.get("APP_ENV", os.getenv("APP_ENV", "development")))
            self.DEBUG: bool = str(kwargs.get("DEBUG", os.getenv("DEBUG", "true"))).lower() in ("true", "1")
            self.LOG_LEVEL: str = str(kwargs.get("LOG_LEVEL", os.getenv("LOG_LEVEL", "INFO")))

            self.HOST: str = str(kwargs.get("HOST", os.getenv("HOST", "0.0.0.0")))
            self.PORT: int = int(kwargs.get("PORT", os.getenv("PORT", 8000)))

            self.GREENHOUSE_ID: str = str(kwargs.get("GREENHOUSE_ID", os.getenv("GREENHOUSE_ID", "GH_001")))
            self.GREENHOUSE_NAME: str = str(kwargs.get("GREENHOUSE_NAME", os.getenv("GREENHOUSE_NAME", "Smart Greenhouse Lab 01")))

            self.DEVICE_TRANSPORT_MODE: str = str(kwargs.get("DEVICE_TRANSPORT_MODE", os.getenv("DEVICE_TRANSPORT_MODE", "mock")))

            self.TEMP_OPEN_THRESHOLD: float = float(kwargs.get("TEMP_OPEN_THRESHOLD", os.getenv("TEMP_OPEN_THRESHOLD", 35.0)))
            self.TEMP_CLOSE_THRESHOLD: float = float(kwargs.get("TEMP_CLOSE_THRESHOLD", os.getenv("TEMP_CLOSE_THRESHOLD", 28.0)))
            self.SOIL_DRY_THRESHOLD: float = float(kwargs.get("SOIL_DRY_THRESHOLD", os.getenv("SOIL_DRY_THRESHOLD", 25.0)))
            self.AIR_HUMIDITY_LOW_THRESHOLD: float = float(kwargs.get("AIR_HUMIDITY_LOW_THRESHOLD", os.getenv("AIR_HUMIDITY_LOW_THRESHOLD", 30.0)))

            self.TEMP_MIN: float = float(kwargs.get("TEMP_MIN", os.getenv("TEMP_MIN", -20.0)))
            self.TEMP_MAX: float = float(kwargs.get("TEMP_MAX", os.getenv("TEMP_MAX", 70.0)))
            self.HUMIDITY_MIN: float = float(kwargs.get("HUMIDITY_MIN", os.getenv("HUMIDITY_MIN", 0.0)))
            self.HUMIDITY_MAX: float = float(kwargs.get("HUMIDITY_MAX", os.getenv("HUMIDITY_MAX", 100.0)))
            self.SOIL_MOISTURE_MIN: float = float(kwargs.get("SOIL_MOISTURE_MIN", os.getenv("SOIL_MOISTURE_MIN", 0.0)))
            self.SOIL_MOISTURE_MAX: float = float(kwargs.get("SOIL_MOISTURE_MAX", os.getenv("SOIL_MOISTURE_MAX", 100.0)))
            self.LIGHT_MIN: float = float(kwargs.get("LIGHT_MIN", os.getenv("LIGHT_MIN", 0.0)))
            self.LIGHT_MAX: float = float(kwargs.get("LIGHT_MAX", os.getenv("LIGHT_MAX", 100000.0)))

            self.STALE_AFTER_SECONDS: int = int(kwargs.get("STALE_AFTER_SECONDS", os.getenv("STALE_AFTER_SECONDS", 30)))
            self.OFFLINE_AFTER_SECONDS: int = int(kwargs.get("OFFLINE_AFTER_SECONDS", os.getenv("OFFLINE_AFTER_SECONDS", 60)))
            self.MIN_COMMAND_INTERVAL_SECONDS: int = int(kwargs.get("MIN_COMMAND_INTERVAL_SECONDS", os.getenv("MIN_COMMAND_INTERVAL_SECONDS", 15)))
            self.TELEMETRY_INTERVAL_SECONDS: int = int(kwargs.get("TELEMETRY_INTERVAL_SECONDS", os.getenv("TELEMETRY_INTERVAL_SECONDS", 5)))
            self.COMMAND_POLL_INTERVAL_SECONDS: int = int(kwargs.get("COMMAND_POLL_INTERVAL_SECONDS", os.getenv("COMMAND_POLL_INTERVAL_SECONDS", 3)))

            self.FIREBASE_DATABASE_URL: str = str(kwargs.get("FIREBASE_DATABASE_URL", os.getenv("FIREBASE_DATABASE_URL", "")))
            self.FIREBASE_CREDENTIALS_PATH: str = str(kwargs.get("FIREBASE_CREDENTIALS_PATH", os.getenv("FIREBASE_CREDENTIALS_PATH", "firebase/serviceAccountKey.json")))

            self.MONGODB_URL: str = str(kwargs.get("MONGODB_URL", os.getenv("MONGODB_URL", "mongodb://localhost:27017")))
            self.MONGODB_DB_NAME: str = str(kwargs.get("MONGODB_DB_NAME", os.getenv("MONGODB_DB_NAME", "smart_greenhouse")))

            cors_raw = kwargs.get("CORS_ORIGINS", os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"))
            if isinstance(cors_raw, str):
                self.CORS_ORIGINS: List[str] = [i.strip() for i in cors_raw.split(",") if i.strip()]
            elif isinstance(cors_raw, list):
                self.CORS_ORIGINS = [str(i) for i in cors_raw]
            else:
                self.CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


settings = Settings()
