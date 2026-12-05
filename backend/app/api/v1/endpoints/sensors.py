"""Sensor ingestion endpoints for HTTP transport and simulator scripts."""

from fastapi import APIRouter, Depends, status

from backend.app.core.logging import logger
from backend.app.schemas.telemetry import TelemetryIngestResponse, TelemetryPayload
from backend.app.services.greenhouse_service import GreenhouseService, get_greenhouse_service

router = APIRouter(prefix="/sensors", tags=["Sensor Ingestion"])


@router.post(
    "/data",
    status_code=status.HTTP_201_CREATED,
    response_model=TelemetryIngestResponse,
    summary="Ingest Device Telemetry via HTTP",
    description="Validates incoming telemetry against sanity bounds and dispatches it through DeviceTransport.",
)
async def ingest_sensor_data(
    payload: TelemetryPayload,
    service: GreenhouseService = Depends(get_greenhouse_service),
) -> TelemetryIngestResponse:
    """Validate and ingest a telemetry reading from an edge device or simulator."""
    normalized = await service.transport.ingest_telemetry(payload)

    logger.info(
        "Ingested telemetry for %s via %s transport (T=%.2f°C, RH=%.1f%%, clock_sync=%s)",
        payload.greenhouse_id,
        service.transport.mode_name,
        payload.temperature,
        payload.air_humidity,
        normalized.clock_synchronized,
    )

    return TelemetryIngestResponse(
        greenhouse_id=payload.greenhouse_id,
        device_timestamp=normalized.device_timestamp,
        server_received_at=normalized.server_received_at,
        effective_timestamp=normalized.effective_timestamp,
        clock_synchronized=normalized.clock_synchronized,
        transport_mode=service.transport.mode_name,
    )
