"""Integration tests for service health and documentation endpoints."""

import pytest
from fastapi.testclient import TestClient
from backend.app.core.config import settings


def test_health_check_returns_healthy(client: TestClient) -> None:
    """Verify that GET /api/v1/health returns HTTP 200 and matches the runtime profile."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "healthy"
    assert data["service"] == settings.APP_NAME
    assert data["version"] == settings.APP_VERSION
    assert data["environment"] == settings.APP_ENV
    assert data["device_transport_mode"] == settings.DEVICE_TRANSPORT_MODE
    assert data["greenhouse_id"] == settings.GREENHOUSE_ID
    assert "timestamp" in data


def test_root_redirects_to_docs(client: TestClient) -> None:
    """Verify that GET / redirects to /docs for developer ergonomics."""
    response = client.get("/", follow_redirects=False)
    assert response.status_code in (301, 302, 307, 308)
    assert response.headers["location"] == "/docs"


def test_openapi_schema_available(client: TestClient) -> None:
    """Verify that /openapi.json generates valid OpenAPI 3.x schema."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert "openapi" in schema
    assert schema["info"]["title"] == settings.APP_NAME
    assert "/api/v1/health" in schema["paths"]
