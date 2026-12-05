"""API v1 router aggregation."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import health, sensors, greenhouse, ai, simulation

api_router = APIRouter(prefix="/api/v1")

# Mount endpoints
api_router.include_router(health.router, tags=["Health & System"])
api_router.include_router(sensors.router, tags=["Sensor Ingestion"])
api_router.include_router(greenhouse.router, tags=["Digital Twin & Equipment Control"])
api_router.include_router(ai.router, tags=["Machine Learning & AI Supervision"])
api_router.include_router(simulation.router, tags=["Simulation Lab Sandbox"])
