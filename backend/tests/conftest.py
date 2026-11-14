"""Pytest fixtures for Smart Greenhouse Backend tests."""

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app


@pytest.fixture
def client() -> TestClient:
    """Synchronous FastAPI TestClient."""
    with TestClient(app=app, base_url="http://testserver") as c:
        yield c
