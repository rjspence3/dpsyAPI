import pytest
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from backend.main import app
from backend.models.project import Project, ProjectResponse
from backend.services.firestore import FirestoreService

client = TestClient(app)


class TestProjectAPI:
    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        from backend.api.auth import get_current_user_uid
        from backend.api.dependencies import get_firestore_service

        self.mock_service = AsyncMock(spec=FirestoreService)
        app.dependency_overrides[get_firestore_service] = lambda: self.mock_service
        app.dependency_overrides[get_current_user_uid] = lambda: "u1"

        yield

        app.dependency_overrides = {}

    def test_create_project_unauthorized(self):
        app.dependency_overrides = {}
        response = client.post("/api/projects/", json={"name": "Test", "schema_definition": {}})
        assert response.status_code in [401, 403]

    def test_create_project_success(self):
        mock_project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="hashed_key",
            schema_definition={"inputs": [{"name": "i", "type": "str", "desc": "d"}], "outputs": [{"name": "o", "type": "str", "desc": "d"}]},
            created_at='2024-01-01T00:00:00', updated_at='2024-01-01T00:00:00',
        )
        self.mock_service.create_project.return_value = (mock_project, "sk_proj_plaintext123")

        payload = {
            "name": "Test",
            "schema_definition": {
                "inputs": [{"name": "i", "type": "str", "desc": "d"}],
                "outputs": [{"name": "o", "type": "str", "desc": "d"}],
            },
        }

        response = client.post("/api/projects/", json=payload)

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "p1"
        assert data["api_key"] == "sk_proj_plaintext123"

    def test_create_project_validation_error(self):
        from backend.core.dynamic import SchemaValidationError
        self.mock_service.create_project.side_effect = SchemaValidationError("Invalid schema")

        payload = {"name": "Test", "schema_definition": {"inputs": []}}

        response = client.post("/api/projects/", json=payload)

        assert response.status_code == 400
        assert "Invalid schema" in response.text

    def test_create_project_exception_logged(self):
        self.mock_service.create_project.side_effect = RuntimeError("DB down")

        payload = {
            "name": "Test",
            "schema_definition": {
                "inputs": [{"name": "i", "type": "str", "desc": "d"}],
                "outputs": [{"name": "o", "type": "str", "desc": "d"}],
            },
        }

        response = client.post("/api/projects/", json=payload)
        assert response.status_code == 500

    def test_list_projects(self):
        mock_project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k1",
            schema_definition={}, created_at='2024-01-01T00:00:00', updated_at='2024-01-01T00:00:00',
        )
        self.mock_service.list_projects.return_value = [mock_project]

        response = client.get("/api/projects/")

        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["id"] == "p1"

    def test_list_projects_with_pagination(self):
        self.mock_service.list_projects.return_value = []

        response = client.get("/api/projects/?limit=10&offset=5")

        assert response.status_code == 200
        self.mock_service.list_projects.assert_called_once()
        call_kwargs = self.mock_service.list_projects.call_args[1]
        assert call_kwargs["limit"] == 10
        assert call_kwargs["offset"] == 5

    def test_get_project_found(self):
        mock_project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k1",
            schema_definition={}, created_at='2024-01-01T00:00:00', updated_at='2024-01-01T00:00:00',
        )
        self.mock_service.get_project.return_value = mock_project

        response = client.get("/api/projects/p1")

        assert response.status_code == 200
        assert response.json()["id"] == "p1"

    def test_get_project_not_found(self):
        self.mock_service.get_project.return_value = None

        response = client.get("/api/projects/p99")

        assert response.status_code == 404
