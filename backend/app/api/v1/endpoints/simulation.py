"""Simulation scenario injection endpoints."""

from typing import Any, Dict, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/simulation", tags=["Simulation Lab Sandbox"])


class ScenarioPayload(BaseModel):
    temperature_override: Optional[float] = Field(default=None, description="Injected air temperature (°C)")
    humidity_override: Optional[float] = Field(default=None, description="Injected air humidity (% RH)")
    solar_radiation_factor: Optional[float] = Field(default=None, description="Solar intensity multiplier")


@router.post("/scenario", summary="Inject Simulation Scenario")
async def inject_scenario(payload: ScenarioPayload) -> Dict[str, Any]:
    """Inject scenario parameters strictly into the detached simulation sandbox."""
    return {
        "status": "APPLIED_TO_SANDBOX",
        "applied_scenario": payload.model_dump(exclude_none=True),
        "warning": "Real actuators are completely isolated. No physical commands dispatched.",
    }
