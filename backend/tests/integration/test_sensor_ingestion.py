"""Integration tests for POST /api/v1/sensors/data HTTP telemetry ingestion."""

from fastapi.testclient import TestClient

from backend.app.services.greenhouse_service import reset_greenhouse_service
from backend.app.services.transport_service import HttpTransport, set_device_transport


def test_ingest_valid_telemetry_returns_201_and_updates_twin(client: TestClient) -> None:
    transport = HttpTransport()
    set_device_transport(transport)
    reset_greenhouse_service(None)
    try:
        payload = {
            "greenhouse_id": "GH_001",
            "temperature": 33.4,
            "air_humidity": 58.0,
            "soil_humidity": 47.5,
            "light_intensity": 920.0,
            "ventilation_angle": 45,
            "last_command_id": "CMD_010",
            "timestamp": "2026-12-03T12:00:00Z",
        }
        res = client.post("/api/v1/sensors/data", json=payload)
        assert res.status_code == 201
        body = res.json()
        assert body["status"] == "accepted"
        assert body["greenhouse_id"] == "GH_001"
        assert body["clock_synchronized"] is True
        assert body["transport_mode"] == "http"

        state_res = client.get("/api/v1/greenhouse/state")
        assert state_res.status_code == 200
        state = state_res.json()
        assert state["temperature"] == 33.4
        assert state["air_humidity"] == 58.0
        assert state["soil_moisture"] == 47.5
        assert state["ventilation"]["confirmed_angle"] == 45
    finally:
        reset_greenhouse_service(None)
        set_device_transport(None)


def test_ingest_unsynced_clock_falls_back_to_server_time(client: TestClient) -> None:
    set_device_transport(HttpTransport())
    reset_greenhouse_service(None)
    try:
        payload = {
            "greenhouse_id": "GH_001",
            "temperature": 25.0,
            "air_humidity": 60.0,
            "soil_humidity": 50.0,
            "light_intensity": 400.0,
            "ventilation_angle": 0,
            "last_command_id": None,
            "timestamp": "1970-01-01T00:00:05Z",
        }
        res = client.post("/api/v1/sensors/data", json=payload)
        assert res.status_code == 201
        body = res.json()
        assert body["clock_synchronized"] is False
        assert body["effective_timestamp"] == body["server_received_at"]
    finally:
        reset_greenhouse_service(None)
        set_device_transport(None)


def test_ingest_malformed_or_out_of_bounds_returns_422(client: TestClient) -> None:
    set_device_transport(HttpTransport())
    reset_greenhouse_service(None)
    try:
        # Temperature out of sanity range [-20, 70]
        bad_temp = {
            "greenhouse_id": "GH_001",
            "temperature": 99.5,
            "air_humidity": 60.0,
            "soil_humidity": 50.0,
            "light_intensity": 400.0,
            "ventilation_angle": 0,
            "timestamp": "2026-12-03T12:00:00Z",
        }
        assert client.post("/api/v1/sensors/data", json=bad_temp).status_code == 422

        # Missing required fields
        assert client.post("/api/v1/sensors/data", json={"greenhouse_id": "GH_001"}).status_code == 422

        # Extra unexpected property
        extra = {**bad_temp, "temperature": 25.0, "unknown_key": "nope"}
        assert client.post("/api/v1/sensors/data", json=extra).status_code == 422
    finally:
        reset_greenhouse_service(None)
        set_device_transport(None)
