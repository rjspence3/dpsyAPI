import pytest
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from backend.main import app
from backend.models.project import Project

client = TestClient(app)

class TestRuntimeAPI:
    """Tests for Runtime Invocation Endpoint."""
    
    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        from backend.api.runtime import get_firestore_service, get_runtime_invoker
        
        # Mock Firestore
        self.mock_firestore = AsyncMock()
        app.dependency_overrides[get_firestore_service] = lambda: self.mock_firestore
        
        # Mock RuntimeInvoker
        self.mock_invoker = AsyncMock()
        app.dependency_overrides[get_runtime_invoker] = lambda: self.mock_invoker
        
        yield
        
        app.dependency_overrides = {}

    def test_invoke_unauthorized(self):
        """Should fail without API key."""
        # Ensure deps are clear for this check if we rely on header check in route
        # Actually header check happens in route dependency, so we need to override that or ensure it fails if key is missing
        # If we use dependency for auth, we should clean it?
        # But if the route relies on Header param, passing no header should fail 422 or 403.
        
        # Let's clean overrides just in case, but my fixture autouses.
        # I'll manually set request with no header.
        
        response = client.post("/api/runtime/invoke", json={"inputs": {}})
        assert response.status_code in [401, 403, 422]

    def test_invoke_success(self):
        """Should invoke program and return result."""
        # Mock project lookup
        self.mock_firestore.get_project_by_api_key.return_value = {
            "id": "p1", "api_key": "sk_test", "schema_definition": {}, "owner_uid": "u1"
        }
        
        # Mock invoker
        self.mock_invoker.invoke.return_value = {"answer": "42"}
        
        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"question": "Meaning?"}}
        
        response = client.post("/api/runtime/invoke", json=payload, headers=headers)
        
        assert response.status_code == 200
        assert response.json()["answer"] == "42"
        
        # Verify invoker called with project info
        assert self.mock_invoker.invoke.called

    def test_invoke_invalid_key(self):
        """Should fail with invalid API key."""
        self.mock_firestore.get_project_by_api_key.return_value = None
        
        headers = {"X-API-Key": "sk_invalid"}
        response = client.post("/api/runtime/invoke", json={"inputs": {}}, headers=headers)
        
        assert response.status_code in [401, 403]
