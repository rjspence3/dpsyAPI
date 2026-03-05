import pytest
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from backend.main import app
from backend.models.job import Job, JobCreate, JobStatus, JobType
from backend.models.project import Project
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.services.cloud_tasks import CloudTasksService

client = TestClient(app)


class TestJobAPI:

    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        from backend.api.auth import get_current_user_uid
        from backend.api.dependencies import get_firestore_service, get_gcs_service, get_cloud_tasks_service

        self.mock_service = AsyncMock(spec=FirestoreService)
        self.mock_gcs = AsyncMock(spec=GCSService)
        self.mock_service.get_project.return_value = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k",
            schema_definition={}, created_at='2024-01-01T00:00:00', updated_at='2024-01-01T00:00:00',
        )
        self.mock_service.get_user.return_value = {"uid": "u1", "credits_balance": 500}

        app.dependency_overrides[get_firestore_service] = lambda: self.mock_service
        app.dependency_overrides[get_gcs_service] = lambda: self.mock_gcs
        app.dependency_overrides[get_current_user_uid] = lambda: "u1"
        app.dependency_overrides[get_cloud_tasks_service] = lambda: None

        yield

        app.dependency_overrides = {}

    def test_create_job_success(self):
        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={}, created_at='2024-01-01T00:00:00',
        )
        self.mock_service.create_job.return_value = mock_job

        payload = {"type": "data_gen", "config": {}}
        response = client.post("/api/projects/p1/jobs/", json=payload)

        assert response.status_code == 200
        assert response.json()["id"] == "j1"

    def test_create_job_idempotency(self):
        existing_job = Job(
            id="j_existing", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.RUNNING,
            config={}, client_request_id="req-123", created_at='2024-01-01T00:00:00',
        )
        self.mock_service.find_existing_job.return_value = existing_job

        payload = {"type": "data_gen", "config": {}, "client_request_id": "req-123"}
        response = client.post("/api/projects/p1/jobs/", json=payload)

        assert response.status_code == 200
        assert response.json()["id"] == "j_existing"
        self.mock_service.create_job.assert_not_called()

    def test_create_job_rejects_excessive_num_examples(self):
        payload = {"type": "data_gen", "config": {"num_examples": 9999}}
        response = client.post("/api/projects/p1/jobs/", json=payload)
        assert response.status_code == 422

    def test_list_jobs(self):
        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={}, created_at='2024-01-01T00:00:00',
        )
        self.mock_service.list_jobs.return_value = [mock_job]

        response = client.get("/api/projects/p1/jobs/")

        assert response.status_code == 200
        assert len(response.json()) == 1

    def test_list_jobs_with_pagination(self):
        self.mock_service.list_jobs.return_value = []
        response = client.get("/api/projects/p1/jobs/?limit=5&offset=10")
        assert response.status_code == 200

    def test_get_job(self):
        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={}, created_at='2024-01-01T00:00:00',
        )
        self.mock_service.get_job.return_value = mock_job

        response = client.get("/api/projects/p1/jobs/j1")

        assert response.status_code == 200
        assert response.json()["id"] == "j1"

    def test_create_job_falls_back_to_background_tasks_when_no_cloud_tasks(self):
        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={}, created_at='2024-01-01T00:00:00',
        )
        self.mock_service.create_job.return_value = mock_job

        payload = {"type": "data_gen", "config": {}}
        response = client.post("/api/projects/p1/jobs/", json=payload)

        assert response.status_code == 200

    def test_create_job_enqueues_to_cloud_tasks_when_configured(self):
        from backend.api.dependencies import get_cloud_tasks_service

        mock_ct = AsyncMock(spec=CloudTasksService)
        mock_ct.enqueue_job.return_value = "tasks/12345"
        app.dependency_overrides[get_cloud_tasks_service] = lambda: mock_ct

        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={"num_examples": 5}, created_at='2024-01-01T00:00:00',
        )
        self.mock_service.create_job.return_value = mock_job

        payload = {"type": "data_gen", "config": {"num_examples": 5}}
        response = client.post("/api/projects/p1/jobs/", json=payload)

        assert response.status_code == 200
        mock_ct.enqueue_job.assert_called_once_with("p1", "j1", "data_gen", {"num_examples": 5})


    def test_create_job_returns_402_insufficient_credits(self):
        self.mock_service.get_user.return_value = {"uid": "u1", "credits_balance": 0}

        payload = {"type": "data_gen", "config": {}}
        response = client.post("/api/projects/p1/jobs/", json=payload)

        assert response.status_code == 402
        assert "Insufficient credits" in response.json()["detail"]

    def test_create_job_succeeds_with_sufficient_credits(self):
        self.mock_service.get_user.return_value = {"uid": "u1", "credits_balance": 500}
        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={}, created_at='2024-01-01T00:00:00',
        )
        self.mock_service.create_job.return_value = mock_job

        payload = {"type": "data_gen", "config": {}}
        response = client.post("/api/projects/p1/jobs/", json=payload)

        assert response.status_code == 200


class TestRunJobRetryGuard:

    @pytest.mark.asyncio
    async def test_run_job_skips_completed_job(self):
        from backend.api.jobs import run_job

        service = AsyncMock(spec=FirestoreService)
        gcs = AsyncMock(spec=GCSService)

        completed_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.COMPLETED,
            config={}, created_at='2024-01-01T00:00:00',
        )
        service.get_job.return_value = completed_job

        await run_job("p1", "j1", JobType.DATA_GEN, {}, service, gcs)

        service.update_job_status.assert_not_called()

    @pytest.mark.asyncio
    async def test_run_job_skips_failed_job(self):
        from backend.api.jobs import run_job

        service = AsyncMock(spec=FirestoreService)
        gcs = AsyncMock(spec=GCSService)

        failed_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.FAILED,
            config={}, created_at='2024-01-01T00:00:00',
        )
        service.get_job.return_value = failed_job

        await run_job("p1", "j1", JobType.DATA_GEN, {}, service, gcs)

        service.update_job_status.assert_not_called()
