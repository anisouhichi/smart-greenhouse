"""Digital Twin, equipment control, history, and alerts endpoints."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.core.logging import logger

router = APIRouter(prefix="/greenhouse", tags=["Digital Twin & Equipment Control"])

# In-memory reactive state holding authoritative digital twin metrics
current_twin_state: Dict[str, Any] = {
    "greenhouse_id": settings.GREENHOUSE_ID,
    "temperature": 28.5,
    "air_humidity": 64.2,
    "soil_moisture": 55.0,
    "light_intensity": 850.0,
    "ventilation": {
        "requested_angle": 0,
        "confirmed_angle": 0,
        "status": "IDLE",
    },
    "mode": "AUTOMATIC",
    "connection_status": "ONLINE",
    "last_sync": datetime.now(timezone.utc).isoformat(),
    "active_alerts": [],
    "predictions": {
        "temperature_plus_15m": 29.8,
        "temperature_plus_30m": 31.4,
        "humidity_plus_15m": 62.0,
        "humidity_plus_30m": 59.5,
        "model_version": "rf_microclimate_v1.2.0",
        "trained_on": "synthetic",
        "sample_count": 8640,
        "is_synthetic": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    },
}

active_alerts_store: List[Dict[str, Any]] = []
control_command_history: List[Dict[str, Any]] = []


class ControlRequest(BaseModel):
    target_angle: int = Field(ge=0, le=90, description="Target angle between 0 and 90 degrees")


class ModeRequest(BaseModel):
    mode: str = Field(description="AUTOMATIC | MANUAL | SIMULATION")


@router.get("/state", summary="Current Digital Twin State")
async def get_twin_state() -> Dict[str, Any]:
    """Return the authoritative, synchronized digital twin state."""
    current_twin_state["last_sync"] = datetime.now(timezone.utc).isoformat()
    return current_twin_state


@router.post("/control", summary="Dispatch Actuator Command")
async def send_control_command(payload: ControlRequest) -> Dict[str, Any]:
    """Arbiter evaluates and dispatches physical servo actuation command."""
    if current_twin_state["mode"] == "SIMULATION":
        raise HTTPException(
            status_code=403,
            detail="SIMULATION MODE: Direct physical command creation is strictly prohibited.",
        )

    cmd_id = f"CMD_{int(datetime.now(timezone.utc).timestamp())}"
    current_twin_state["ventilation"]["requested_angle"] = payload.target_angle
    current_twin_state["ventilation"]["status"] = "PENDING"

    # In mock transport, auto-confirm after 1 second simulated physical transition
    current_twin_state["ventilation"]["confirmed_angle"] = payload.target_angle
    current_twin_state["ventilation"]["status"] = "ACKNOWLEDGED"

    cmd_record = {
        "command_id": cmd_id,
        "target_angle": payload.target_angle,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "ACKNOWLEDGED",
    }
    control_command_history.append(cmd_record)
    logger.info("Control command %s executed: target_angle=%d°", cmd_id, payload.target_angle)

    return {"command_id": cmd_id, "status": "ACKNOWLEDGED", "angle": payload.target_angle}


@router.post("/mode", summary="Switch Operating Mode")
async def set_operating_mode(payload: ModeRequest) -> Dict[str, Any]:
    """Switch operating mode between AUTOMATIC, MANUAL, and SIMULATION."""
    valid_modes = ("AUTOMATIC", "MANUAL", "SIMULATION")
    mode_upper = payload.mode.upper()
    if mode_upper not in valid_modes:
        raise HTTPException(status_code=400, detail=f"Invalid mode. Choose from {valid_modes}")

    current_twin_state["mode"] = mode_upper
    logger.info("Operating mode changed to %s", mode_upper)
    return {"mode": mode_upper, "status": "SWITCHED"}


@router.get("/history", summary="Telemetry Time Series Archive")
async def get_telemetry_history(
    range: str = Query(default="24h", description="Time window (1h, 6h, 24h, 7d)")
) -> List[Dict[str, Any]]:
    """Return historical time series data points."""
    now = datetime.now(timezone.utc).timestamp()
    points = []
    # Generate 24 historical points
    for i in range(24, 0, -1):
        ts = datetime.fromtimestamp(now - i * 3600, tz=timezone.utc)
        points.append({
            "timestamp": ts.strftime("%H:%M"),
            "temperature": round(24.0 + (i % 6) * 1.5, 1),
            "air_humidity": round(75.0 - (i % 6) * 2.0, 1),
            "soil_moisture": round(58.0 - i * 0.2, 1),
            "light_intensity": max(0, 800 - abs(12 - (i % 24)) * 60),
            "ventilation_angle": 90 if (i % 6) >= 4 else 0,
        })
    return points


@router.get("/alerts", summary="Active & Historical Alerts")
async def get_alerts() -> List[Dict[str, Any]]:
    """Return list of current active alerts and recent audit history."""
    return active_alerts_store


@router.post("/alerts/{alert_id}/acknowledge", summary="Acknowledge Alert")
async def acknowledge_alert(alert_id: str) -> Dict[str, str]:
    """Mark an active alert as operator acknowledged."""
    for alert in active_alerts_store:
        if alert.get("alert_id") == alert_id:
            alert["status"] = "RESOLVED"
            alert["resolved_at"] = datetime.now(timezone.utc).isoformat()
            return {"status": "ACKNOWLEDGED", "alert_id": alert_id}
    return {"status": "NOT_FOUND", "alert_id": alert_id}
