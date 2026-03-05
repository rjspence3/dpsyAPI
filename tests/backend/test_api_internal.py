import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.models.project import Project
from backend.models.job import Job, JobStatus, JobType

client = TestClient(app)


class TestInternalJobExecute:

    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        from backend.api.dependencies import get_firestore_service, get_gcs_service

        self.mock_service = AsyncMock(spec=FirestoreService)
        self.mock_gcs = AsyncMock(spec=GCSService)
        self.mock_service.get_project.return_value = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k",
            schema_definition={}, created_at="2024-01-01T00:00:00", updated_at="2024-01-01T00:00:00",
        )
        self.mock_service.get_job.return_value = None

        app.dependency_overrides[get_firestore_service] = lambda: self.mock_service
        app.dependency_overrides[get_gcs_service] = lambda: self.mock_gcs

        yield

        app.dependency_overrides = {}

    def test_execute_job_succeeds_in_dev(self):
        payload = {
            "project_id": "p1",
            "job_id": "j1",
            "job_type": "data_gen",
            "config": {"num_examples": 5},
        }

        with patch("backend.api.internal.run_job", new_callable=AsyncMock) as mock_run:
            response = client.post("/internal/jobs/execute", json=payload)

        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_execute_job_calls_run_job(self):
        payload = {
            "project_id": "p1",
            "job_id": "j1",
            "job_type": "data_gen",
            "config": {},
        }

        with patch("backend.api.internal.run_job", new_callable=AsyncMock) as mock_run:
            client.post("/internal/jobs/execute", json=payload)
            mock_run.assert_called_once()
            args = mock_run.call_args[0]
            assert args[0] == "p1"
            assert args[1] == "j1"
            assert args[2] == JobType.DATA_GEN

    def test_execute_job_rejects_without_header_in_production(self):
        payload = {
            "project_id": "p1",
            "job_id": "j1",
            "job_type": "data_gen",
            "config": {},
        }

        with patch("backend.api.internal.settings") as mock_settings:
            mock_settings.ENVIRONMENT = "production"
            response = client.post("/internal/jobs/execute", json=payload)

        assert response.status_code == 403

    def test_execute_job_allows_with_header_in_production(self):
        payload = {
            "project_id": "p1",
            "job_id": "j1",
            "job_type": "data_gen",
            "config": {},
        }

        with patch("backend.api.internal.settings") as mock_settings, \
             patch("backend.api.internal.run_job", new_callable=AsyncMock):
            mock_settings.ENVIRONMENT = "production"
            response = client.post(
                "/internal/jobs/execute",
                json=payload,
                headers={"X-CloudTasks-TaskName": "test-task"},
            )

        assert response.status_code == 200

    def test_execute_job_invalid_job_type(self):
        payload = {
            "project_id": "p1",
            "job_id": "j1",
            "job_type": "invalid_type",
            "config": {},
        }
        response = client.post("/internal/jobs/execute", json=payload)
        assert response.status_code in [422, 500]


class TestInternalJobRecover:

    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        from backend.api.dependencies import get_firestore_service

        self.mock_service = AsyncMock(spec=FirestoreService)
        app.dependency_overrides[get_firestore_service] = lambda: self.mock_service

        yield

        app.dependency_overrides = {}

    def test_recover_returns_count(self):
        self.mock_service.recover_stuck_jobs.return_value = 3

        response = client.post("/internal/jobs/recover")

        assert response.status_code == 200
        assert response.json()["recovered"] == 3

    def test_recover_rejects_without_header_in_production(self):
        with patch("backend.api.internal.settings") as mock_settings:
            mock_settings.ENVIRONMENT = "production"
            response = client.post("/internal/jobs/recover")

        assert response.status_code == 403

    def test_recover_allows_with_header_in_production(self):
        self.mock_service.recover_stuck_jobs.return_value = 0

        with patch("backend.api.internal.settings") as mock_settings:
            mock_settings.ENVIRONMENT = "production"
            response = client.post(
                "/internal/jobs/recover",
                headers={"X-CloudTasks-TaskName": "recovery-task"},
            )

        assert response.status_code == 200
