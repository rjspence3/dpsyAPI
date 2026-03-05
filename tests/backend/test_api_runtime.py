import pytest
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


class TestRuntimeAPI:

    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        from backend.api.dependencies import get_firestore_service
        from backend.api.runtime import get_runtime_invoker

        self.mock_firestore = AsyncMock()
        self.mock_invoker = AsyncMock()

        app.dependency_overrides[get_firestore_service] = lambda: self.mock_firestore
        app.dependency_overrides[get_runtime_invoker] = lambda: self.mock_invoker

        yield

        app.dependency_overrides = {}

    def test_invoke_unauthorized(self):
        response = client.post("/api/runtime/invoke", json={"inputs": {"q": "test"}})
        assert response.status_code in [401, 403, 422]

    def test_invoke_success(self):
        self.mock_firestore.get_project_by_api_key.return_value = {
            "id": "p1", "api_key": "sk_test", "schema_definition": {}, "owner_uid": "u1",
        }
        self.mock_invoker.invoke.return_value = {"answer": "42"}

        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"question": "Meaning?"}}

        response = client.post("/api/runtime/invoke", json=payload, headers=headers)

        assert response.status_code == 200
        assert response.json()["answer"] == "42"
        assert self.mock_invoker.invoke.called

    def test_invoke_invalid_key(self):
        self.mock_firestore.get_project_by_api_key.return_value = None

        headers = {"X-API-Key": "sk_invalid"}
        response = client.post("/api/runtime/invoke", json={"inputs": {"q": "test"}}, headers=headers)

        assert response.status_code in [401, 403]

    def test_invoke_empty_inputs_rejected(self):
        headers = {"X-API-Key": "sk_test"}
        response = client.post("/api/runtime/invoke", json={"inputs": {}}, headers=headers)
        assert response.status_code == 422

    def test_invoke_too_many_keys_rejected(self):
        self.mock_firestore.get_project_by_api_key.return_value = {"id": "p1"}
        headers = {"X-API-Key": "sk_test"}
        big_inputs = {f"key_{i}": "val" for i in range(25)}
        response = client.post("/api/runtime/invoke", json={"inputs": big_inputs}, headers=headers)
        assert response.status_code == 422

    def test_invoke_long_value_rejected(self):
        self.mock_firestore.get_project_by_api_key.return_value = {"id": "p1"}
        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"q": "x" * 20_000}}
        response = client.post("/api/runtime/invoke", json=payload, headers=headers)
        assert response.status_code == 422

    def test_invoke_exception_returns_500(self):
        self.mock_firestore.get_project_by_api_key.return_value = {"id": "p1"}
        self.mock_invoker.invoke.side_effect = RuntimeError("boom")

        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"q": "test"}}
        response = client.post("/api/runtime/invoke", json=payload, headers=headers)
        assert response.status_code == 500


class TestSchemaValidation:

    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        from backend.api.dependencies import get_firestore_service
        from backend.api.runtime import get_runtime_invoker

        self.mock_firestore = AsyncMock()
        self.mock_invoker = AsyncMock()
        self.mock_invoker.invoke.return_value = {"answer": "42"}

        app.dependency_overrides[get_firestore_service] = lambda: self.mock_firestore
        app.dependency_overrides[get_runtime_invoker] = lambda: self.mock_invoker

        yield

        app.dependency_overrides = {}

    def _project_with_schema(self):
        return {
            "id": "p1",
            "api_key": "sk_test",
            "owner_uid": "u1",
            "schema_definition": {
                "inputs": [
                    {"name": "question", "type": "str", "desc": "The question"},
                    {"name": "count", "type": "int", "desc": "Number"},
                ],
                "outputs": [{"name": "answer", "type": "str", "desc": "The answer"}],
            },
        }

    def test_missing_required_field_returns_422(self):
        self.mock_firestore.get_project_by_api_key.return_value = self._project_with_schema()

        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"question": "test"}}
        response = client.post("/api/runtime/invoke", json=payload, headers=headers)

        assert response.status_code == 422
        assert "count" in response.json()["detail"]

    def test_unexpected_field_returns_422(self):
        self.mock_firestore.get_project_by_api_key.return_value = self._project_with_schema()

        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"question": "test", "count": 5, "extra": "bad"}}
        response = client.post("/api/runtime/invoke", json=payload, headers=headers)

        assert response.status_code == 422
        assert "extra" in response.json()["detail"]

    def test_type_mismatch_returns_422(self):
        self.mock_firestore.get_project_by_api_key.return_value = self._project_with_schema()

        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"question": "test", "count": "not_a_number"}}
        response = client.post("/api/runtime/invoke", json=payload, headers=headers)

        assert response.status_code == 422
        assert "count" in response.json()["detail"]

    def test_valid_inputs_pass_validation(self):
        self.mock_firestore.get_project_by_api_key.return_value = self._project_with_schema()

        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"question": "What is DSPy?", "count": 3}}
        response = client.post("/api/runtime/invoke", json=payload, headers=headers)

        assert response.status_code == 200
        self.mock_invoker.invoke.assert_called_once()

    def test_empty_schema_skips_validation(self):
        self.mock_firestore.get_project_by_api_key.return_value = {
            "id": "p1", "api_key": "sk_test", "schema_definition": {},
        }

        headers = {"X-API-Key": "sk_test"}
        payload = {"inputs": {"anything": "goes"}}
        response = client.post("/api/runtime/invoke", json=payload, headers=headers)

        assert response.status_code == 200
