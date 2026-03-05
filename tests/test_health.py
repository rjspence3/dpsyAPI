import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch, MagicMock


def test_health_endpoint_returns_200_when_healthy():
    from backend.main import app
    from backend.api.dependencies import get_firestore_service, get_gcs_service

    mock_fs = AsyncMock()
    mock_fs.get_user.return_value = None
    mock_gcs = AsyncMock()
    mock_gcs.check_bucket.return_value = True

    app.dependency_overrides[get_firestore_service] = lambda: mock_fs
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs

    client = TestClient(app)
    response = client.get("/health")
    data = response.json()
    assert response.status_code == 200
    assert data["status"] == "ok"
    assert data["version"] == "1.0.0"
    assert data["checks"]["firestore"] == "ok"
    assert data["checks"]["gcs"] == "ok"

    app.dependency_overrides = {}


def test_health_endpoint_includes_timestamp():
    from backend.main import app
    from backend.api.dependencies import get_firestore_service, get_gcs_service

    mock_fs = AsyncMock()
    mock_fs.get_user.return_value = None
    mock_gcs = AsyncMock()
    mock_gcs.check_bucket.return_value = True

    app.dependency_overrides[get_firestore_service] = lambda: mock_fs
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs

    client = TestClient(app)
    response = client.get("/health")
    assert "timestamp" in response.json()

    app.dependency_overrides = {}


def test_health_endpoint_includes_checks():
    from backend.main import app
    from backend.api.dependencies import get_firestore_service, get_gcs_service

    mock_fs = AsyncMock()
    mock_fs.get_user.return_value = None
    mock_gcs = AsyncMock()
    mock_gcs.check_bucket.return_value = True

    app.dependency_overrides[get_firestore_service] = lambda: mock_fs
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs

    client = TestClient(app)
    response = client.get("/health")
    data = response.json()
    assert "checks" in data
    assert "firestore" in data["checks"]
    assert "gcs" in data["checks"]

    app.dependency_overrides = {}


def test_health_endpoint_has_security_headers():
    from backend.main import app
    from backend.api.dependencies import get_firestore_service, get_gcs_service

    mock_fs = AsyncMock()
    mock_fs.get_user.return_value = None
    mock_gcs = AsyncMock()
    mock_gcs.check_bucket.return_value = True

    app.dependency_overrides[get_firestore_service] = lambda: mock_fs
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs

    client = TestClient(app)
    response = client.get("/health")
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert "max-age" in response.headers.get("Strict-Transport-Security", "")

    app.dependency_overrides = {}


def test_health_returns_503_when_firestore_degraded():
    from backend.main import app
    from backend.api.dependencies import get_firestore_service, get_gcs_service

    mock_fs = AsyncMock()
    mock_fs.get_user.side_effect = Exception("Connection refused")
    mock_gcs = AsyncMock()
    mock_gcs.check_bucket.return_value = True

    app.dependency_overrides[get_firestore_service] = lambda: mock_fs
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs

    client = TestClient(app)
    response = client.get("/health")
    data = response.json()

    assert response.status_code == 503
    assert data["status"] == "degraded"
    assert data["checks"]["firestore"] == "degraded"
    assert data["checks"]["gcs"] == "ok"

    app.dependency_overrides = {}


def test_health_returns_503_when_gcs_degraded():
    from backend.main import app
    from backend.api.dependencies import get_firestore_service, get_gcs_service

    mock_fs = AsyncMock()
    mock_fs.get_user.return_value = None
    mock_gcs = AsyncMock()
    mock_gcs.check_bucket.return_value = False

    app.dependency_overrides[get_firestore_service] = lambda: mock_fs
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs

    client = TestClient(app)
    response = client.get("/health")
    data = response.json()

    assert response.status_code == 503
    assert data["status"] == "degraded"
    assert data["checks"]["gcs"] == "degraded"

    app.dependency_overrides = {}


def test_health_returns_request_id_header():
    from backend.main import app
    from backend.api.dependencies import get_firestore_service, get_gcs_service

    mock_fs = AsyncMock()
    mock_fs.get_user.return_value = None
    mock_gcs = AsyncMock()
    mock_gcs.check_bucket.return_value = True

    app.dependency_overrides[get_firestore_service] = lambda: mock_fs
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs

    client = TestClient(app)
    response = client.get("/health")
    assert "X-Request-Id" in response.headers

    app.dependency_overrides = {}


def test_health_echoes_provided_request_id():
    from backend.main import app
    from backend.api.dependencies import get_firestore_service, get_gcs_service

    mock_fs = AsyncMock()
    mock_fs.get_user.return_value = None
    mock_gcs = AsyncMock()
    mock_gcs.check_bucket.return_value = True

    app.dependency_overrides[get_firestore_service] = lambda: mock_fs
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs

    client = TestClient(app)
    response = client.get("/health", headers={"X-Request-Id": "my-trace-123"})
    assert response.headers["X-Request-Id"] == "my-trace-123"

    app.dependency_overrides = {}
