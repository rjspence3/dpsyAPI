import pytest
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from backend.main import app
from backend.models.project import ProjectCreate, Project
from backend.services.firestore import FirestoreService

# We need to verify auth dependency override separately or integrally
# For unit testing the route logic, overriding the dependency is best.

client = TestClient(app)

class TestProjectAPI:
    """Tests for Project CRUD Endpoints."""
    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        """Override dependencies for all tests."""
        from backend.api.auth import get_current_user_uid
        from backend.api.projects import get_firestore_service
        
        # Mock Firestore Service
        self.mock_service = AsyncMock(spec=FirestoreService)
        app.dependency_overrides[get_firestore_service] = lambda: self.mock_service
        
        # Mock Auth
        app.dependency_overrides[get_current_user_uid] = lambda: "u1"
        
        yield
        
        app.dependency_overrides = {}

    def test_create_project_unauthorized(self):
        """Should return 401 if no user token."""
        # Clean overrides for this specific test to sim unauthorized
        app.dependency_overrides = {} 
        response = client.post("/api/projects/", json={"name": "Test", "schema_definition": {}})
        assert response.status_code in [401, 403]

    def test_create_project_success(self):
        """Should create project and return 200/201."""
        mock_project = Project(
            id="p1", 
            owner_uid="u1", 
            name="Test", 
            api_key="k1", 
            schema_definition={"inputs": [{"name": "i", "type": "str", "desc": "d"}], "outputs": [{"name": "o", "type": "str", "desc": "d"}]}, 
            created_at='2024-01-01T00:00:00', 
            updated_at='2024-01-01T00:00:00'
        )
        self.mock_service.create_project.return_value = mock_project
        
        payload = {
            "name": "Test", 
            "schema_definition": {
                "inputs": [{"name": "i", "type": "str", "desc": "d"}], 
                "outputs": [{"name": "o", "type": "str", "desc": "d"}]
            }
        }
        
        response = client.post("/api/projects/", json=payload)
        
        assert response.status_code == 200
        assert response.json()["id"] == "p1"

    def test_create_project_validation_error(self):
        """Should return 422 for invalid schema."""
        from backend.core.dynamic import SchemaValidationError
        self.mock_service.create_project.side_effect = SchemaValidationError("Invalid schema")
        
        payload = {"name": "Test", "schema_definition": {"inputs": []}}
        
        response = client.post("/api/projects/", json=payload)
        
        assert response.status_code == 400
        assert "Invalid schema" in response.text

    def test_list_projects(self):
        """Should return list of projects for user."""
        mock_project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k1", 
            schema_definition={}, created_at='2024-01-01T00:00:00', updated_at='2024-01-01T00:00:00'
        )
        self.mock_service.list_projects.return_value = [mock_project]
        
        response = client.get("/api/projects/")
        
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["id"] == "p1"
        self.mock_service.list_projects.assert_called_with(owner_uid="u1")

    def test_get_project_found(self):
        """Should return project if found."""
        mock_project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k1", 
            schema_definition={}, created_at='2024-01-01T00:00:00', updated_at='2024-01-01T00:00:00'
        )
        self.mock_service.get_project.return_value = mock_project
        
        response = client.get("/api/projects/p1")
        
        assert response.status_code == 200
        assert response.json()["id"] == "p1"

    def test_get_project_not_found(self):
        """Should return 404."""
        self.mock_service.get_project.return_value = None
        
        response = client.get("/api/projects/p99")
        
        assert response.status_code == 404

