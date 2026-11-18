"""Pytest fixtures for Smart Greenhouse Backend tests."""

import pytest
from typing import Generator, Any


@pytest.fixture
def client() -> Generator[Any, None, None]:
    """Synchronous FastAPI TestClient loaded lazily."""
    from fastapi.testclient import TestClient
    from backend.app.main import app
    
    with TestClient(app=app, base_url="http://testserver") as c:
        yield c
