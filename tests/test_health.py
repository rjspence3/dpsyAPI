import pytest
from fastapi.testclient import TestClient
import sys
import os

# Add backend to path so we can import from it
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

def test_health_endpoint_returns_200():
    """Health endpoint should return 200 with status ok."""
    # Import inside test to allow test collection even if backend is broken initially
    from backend.main import app
    client = TestClient(app)
    response = client.get("/health")
    data = response.json()
    assert response.status_code == 200
    assert data["status"] == "ok"
    assert data["version"] == "1.0.0"

def test_health_endpoint_includes_timestamp():
    """Health endpoint should include server timestamp."""
    from backend.main import app
    client = TestClient(app)
    response = client.get("/health")
    assert "timestamp" in response.json()
