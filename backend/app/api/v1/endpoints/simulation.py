"""Simulation scenario injection endpoints."""

from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.app.services.greenhouse_service import GreenhouseService, get_greenhouse_service

router = APIRouter(prefix="/simulation", tags=["Simulation Lab Sandbox"])


class ScenarioPayload(BaseModel):
    temperature_override: Optional[float] = Field(default=None, description="Injected air temperature (°C)")
    humidity_override: Optional[float] = Field(default=None, description="Injected air humidity (% RH)")
    solar_radiation_factor: Optional[float] = Field(default=None, description="Solar intensity multiplier")


@router.post("/scenario", summary="Inject Simulation Scenario")
async def inject_scenario(
    payload: ScenarioPayload,
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> Dict[str, Any]:
    """Inject scenario parameters strictly into the detached simulation sandbox."""
    result = service.arbiter.run_simulation_scenario(
        temperature_override=payload.temperature_override,
        humidity_override=payload.humidity_override,
        solar_radiation_factor=payload.solar_radiation_factor,
    )
    result["applied_scenario"] = payload.model_dump(exclude_none=True)
    service.repository.save_simulation_result(service.twin.state.greenhouse_id, result)
    return result
