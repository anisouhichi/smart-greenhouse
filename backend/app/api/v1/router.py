"""API v1 router aggregation."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import health

api_router = APIRouter(prefix="/api/v1")

# Mount endpoints
api_router.include_router(health.router, tags=["Health & System"])
