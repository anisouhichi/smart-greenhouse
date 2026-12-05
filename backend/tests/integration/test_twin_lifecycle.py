"""Integration tests for DigitalTwin, ControlArbiter, and Simulation isolation endpoints."""

from fastapi.testclient import TestClient

from backend.app.services.greenhouse_service import reset_greenhouse_service
from backend.app.services.transport_service import HttpTransport, set_device_transport


def test_automatic_telemetry_triggers_pending_command_and_alert(client: TestClient) -> None:
    set_device_transport(HttpTransport())
    reset_greenhouse_service(None)
    try:
        res = client.post(
            "/api/v1/sensors/data",
            json={
                "greenhouse_id": "GH_001",
                "temperature": 38.0,
                "air_humidity": 55.0,
                "soil_humidity": 48.0,
                "light_intensity": 900.0,
                "ventilation_angle": 0,
                "last_command_id": None,
                "timestamp": "2026-12-05T12:00:00Z",
            },
        )
        assert res.status_code == 201

        state = client.get("/api/v1/greenhouse/state").json()
        assert state["temperature"] == 38.0
        assert state["ventilation"]["requested_angle"] == 90
        assert state["ventilation"]["confirmed_angle"] == 0
        assert state["ventilation"]["status"] == "PENDING"
        assert any(a["type"] == "HIGH_TEMPERATURE" for a in state["active_alerts"])
    finally:
        reset_greenhouse_service(None)
        set_device_transport(None)


def test_simulation_mode_blocks_control_and_isolates_scenario(client: TestClient) -> None:
    set_device_transport(HttpTransport())
    reset_greenhouse_service(None)
    try:
        mode_res = client.post("/api/v1/greenhouse/mode", json={"mode": "SIMULATION"})
        assert mode_res.status_code == 200
        assert mode_res.json()["mode"] == "SIMULATION"

        ctrl_res = client.post("/api/v1/greenhouse/control", json={"target_angle": 90})
        assert ctrl_res.status_code == 403

        sim_res = client.post(
            "/api/v1/simulation/scenario",
            json={"temperature_override": 41.0, "humidity_override": 40.0},
        )
        assert sim_res.status_code == 200
        sim_body = sim_res.json()
        assert sim_body["status"] == "APPLIED_TO_SANDBOX"
        assert sim_body["hysteresis_decision"]["target_angle"] == 90

        # Real physical state must remain untouched
        real_state = client.get("/api/v1/greenhouse/state").json()
        assert real_state["temperature"] == 28.5
        assert real_state["ventilation"]["requested_angle"] == 0
    finally:
        reset_greenhouse_service(None)
        set_device_transport(None)


def test_sse_stream_and_command_history_endpoints(client: TestClient) -> None:
    set_device_transport(HttpTransport())
    reset_greenhouse_service(None)
    try:
        client.post("/api/v1/greenhouse/mode", json={"mode": "MANUAL"})
        ctrl_res = client.post("/api/v1/greenhouse/control", json={"target_angle": 45})
        assert ctrl_res.status_code == 200

        cmds = client.get("/api/v1/greenhouse/commands").json()
        assert len(cmds) >= 1
        assert cmds[0]["target_angle"] == 45

        with client.stream("GET", "/api/v1/greenhouse/stream?max_events=1") as response:
            assert response.status_code == 200
            assert "text/event-stream" in response.headers["content-type"]
            body = "".join(response.iter_text())
            assert "event: twin_state" in body
            assert '"requested_angle": 45' in body
    finally:
        reset_greenhouse_service(None)
        set_device_transport(None)
