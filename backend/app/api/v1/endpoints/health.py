"""Health check endpoint.

Provides service liveness, metadata, and active transport mode.
"""

from datetime import datetime, timezone
from typing import Dict, Any
from fastapi import APIRouter
from backend.app.core.config import settings

router = APIRouter()


@router.get(
    "/health",
    summary="Service Health & Liveness",
    description="Returns current service status, active transport mode, and deployment metadata.",
    response_model=Dict[str, Any],
)
async def get_health() -> Dict[str, Any]:
    """Return runtime health status and configuration profile."""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "device_transport_mode": settings.DEVICE_TRANSPORT_MODE,
        "greenhouse_id": settings.GREENHOUSE_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
