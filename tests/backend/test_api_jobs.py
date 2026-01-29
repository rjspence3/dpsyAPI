import pytest
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from backend.main import app
from backend.models.job import Job, JobCreate, JobStatus, JobType
from backend.services.firestore import FirestoreService

client = TestClient(app)

from backend.models.project import Project

class TestJobAPI:
    """Tests for Job Endpoints."""
    
    @pytest.fixture(autouse=True)
    def override_dependencies(self):
        from backend.api.auth import get_current_user_uid
        from backend.api.jobs import get_firestore_service
        
        self.mock_service = AsyncMock(spec=FirestoreService)
        # Configure get_project to return a valid project owned by u1 for access check
        self.mock_service.get_project.return_value = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k", 
            schema_definition={}, created_at='2024-01-01T00:00:00', updated_at='2024-01-01T00:00:00'
        )

        app.dependency_overrides[get_firestore_service] = lambda: self.mock_service
        app.dependency_overrides[get_current_user_uid] = lambda: "u1"
        
        yield
        
        app.dependency_overrides = {}

    def test_create_job_success(self):
        """Should create job."""
        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={}, created_at='2024-01-01T00:00:00'
        )
        self.mock_service.create_job.return_value = mock_job
        
        payload = {"type": "data_gen", "config": {}}
        response = client.post("/api/projects/p1/jobs/", json=payload)
        
        assert response.status_code == 200
        assert response.json()["id"] == "j1"

    def test_list_jobs(self):
        """Should list jobs for project."""
        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={}, created_at='2024-01-01T00:00:00'
        )
        self.mock_service.list_jobs.return_value = [mock_job]
        
        # Ensure verification mock is set (handled by fixture)
        
        response = client.get("/api/projects/p1/jobs/")
        
        assert response.status_code == 200
        assert len(response.json()) == 1
        
    def test_get_job(self):
        """Should get job details."""
        mock_job = Job(
            id="j1", project_id="p1", type=JobType.DATA_GEN, status=JobStatus.QUEUED,
            config={}, created_at='2024-01-01T00:00:00'
        )
        self.mock_service.get_job.return_value = mock_job
        
        response = client.get("/api/projects/p1/jobs/j1")
        
        assert response.status_code == 200
        assert response.json()["id"] == "j1"
