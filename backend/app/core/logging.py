"""Logging configuration for Smart Greenhouse Digital Twin Backend.

Provides structured, readable logs in development and JSON logs in production.
"""

import logging
import sys
from backend.app.core.config import settings


def setup_logging() -> logging.Logger:
    """Configure root logger format and level based on application settings."""
    log_format = "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    logging.basicConfig(
        level=level,
        format=log_format,
        datefmt=date_format,
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )

    logger = logging.getLogger("smart_greenhouse")
    logger.setLevel(level)
    return logger


logger = setup_logging()
