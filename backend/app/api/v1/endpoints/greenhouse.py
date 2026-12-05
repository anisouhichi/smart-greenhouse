"""Digital Twin, equipment control, history, alerts, and SSE stream endpoints."""

import asyncio
from datetime import datetime, timedelta, timezone
import json
from typing import Any, AsyncGenerator, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from backend.app.control.arbiter import SimulationIsolationError
from backend.app.core.logging import logger
from backend.app.schemas.control import ControlRequest, ModeRequest
from backend.app.services.greenhouse_service import GreenhouseService, get_greenhouse_service

router = APIRouter(prefix="/greenhouse", tags=["Digital Twin & Equipment Control"])


@router.get("/state", summary="Current Digital Twin State")
async def get_twin_state(
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> Dict[str, Any]:
    """Return the authoritative, synchronized digital twin state."""
    await service.refresh_liveness()
    return service.twin.state.model_dump(mode="json")


@router.post("/control", summary="Dispatch Actuator Command")
async def send_control_command(
    payload: ControlRequest,
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> Dict[str, Any]:
    """Arbiter evaluates and dispatches physical servo actuation command."""
    try:
        cmd = await service.dispatch_manual_command(payload.target_angle)
    except SimulationIsolationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    logger.info("Control command %s dispatched: target_angle=%d°", cmd.command_id, cmd.target_angle)
    return {
        "command_id": cmd.command_id,
        "status": service.twin.state.ventilation.status,
        "angle": cmd.target_angle,
    }


@router.post("/mode", summary="Switch Operating Mode")
async def set_operating_mode(
    payload: ModeRequest,
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> Dict[str, Any]:
    """Switch operating mode between AUTOMATIC, MANUAL, and SIMULATION."""
    mode = service.twin.set_mode(payload.mode)
    logger.info("Operating mode changed to %s", mode)
    return {"mode": mode, "status": "SWITCHED"}


@router.get("/history", summary="Telemetry Time Series Archive")
async def get_telemetry_history(
    range: str = Query(default="24h", description="Time window (1h, 6h, 24h, 7d)"),
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> List[Dict[str, Any]]:
    """Return historical time series data points from repository or synthetic baseline."""
    window_hours = {"1h": 1, "6h": 6, "24h": 24, "7d": 168}.get(range, 24)
    since = datetime.now(timezone.utc) - timedelta(hours=window_hours)
    rows = service.repository.get_readings(service.twin.state.greenhouse_id, since=since, limit=200)
    if rows:
        return [
            {
                "timestamp": item["timestamp"].strftime("%H:%M:%S")
                if isinstance(item["timestamp"], datetime)
                else str(item["timestamp"]),
                "temperature": item["temperature"],
                "air_humidity": item["air_humidity"],
                "soil_moisture": item["soil_humidity"],
                "light_intensity": item["light_intensity"],
                "ventilation_angle": item["ventilation_angle"],
            }
            for item in rows
        ]

    # Fallback baseline series when no readings have been ingested yet
    now = datetime.now(timezone.utc).timestamp()
    points = []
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


@router.get("/commands", summary="Command Lifecycle Log")
async def get_command_history(
    limit: int = Query(default=25, ge=1, le=200),
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> List[Dict[str, Any]]:
    """Return recent actuator command history from persistence repository."""
    rows = service.repository.get_command_history(service.twin.state.greenhouse_id, limit=limit)
    serialized: List[Dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        for key in ("timestamp", "expires_at", "acked_at"):
            val = item.get(key)
            if isinstance(val, datetime):
                item[key] = val.isoformat()
        serialized.append(item)
    return serialized


@router.get("/stream", summary="Live Twin State SSE Stream")
async def stream_twin_state(
    request: Request,
    max_events: Optional[int] = Query(default=None, ge=1, description="Optional cap on emitted events (used in tests)."),
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> StreamingResponse:
    """Server-Sent Events (SSE) stream pushing authoritative TwinState updates."""

    async def event_generator() -> AsyncGenerator[str, None]:
        last_payload: Optional[str] = None
        emitted = 0
        idle_ticks = 0

        while True:
            if await request.is_disconnected():
                break

            await service.refresh_liveness()
            payload_json = json.dumps(service.twin.state.model_dump(mode="json"))

            if payload_json != last_payload:
                last_payload = payload_json
                idle_ticks = 0
                emitted += 1
                yield f"event: twin_state\ndata: {payload_json}\n\n"
                if max_events is not None and emitted >= max_events:
                    break
            else:
                idle_ticks += 1
                if idle_ticks >= 15:
                    idle_ticks = 0
                    yield ": keepalive\n\n"

            await asyncio.sleep(1.0)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/alerts", summary="Active & Historical Alerts")
async def get_alerts(
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> List[Dict[str, Any]]:
    """Return list of current active alerts and recent audit history."""
    await service.refresh_liveness()
    return [alert.model_dump(mode="json") for alert in service.alerts.get_all_alerts()]


@router.post("/alerts/{alert_id}/acknowledge", summary="Acknowledge Alert")
async def acknowledge_alert(
    alert_id: str,
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> Dict[str, str]:
    """Mark an active alert as operator acknowledged."""
    resolved = service.alerts.acknowledge_alert(alert_id)
    if resolved is not None:
        service.twin.sync_alerts(service.alerts.get_active_alerts())
        return {"status": "ACKNOWLEDGED", "alert_id": alert_id}
    return {"status": "NOT_FOUND", "alert_id": alert_id}
