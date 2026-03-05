import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime, timezone
import json
import secrets

from backend.main import app
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.api.auth import get_current_user_uid
from backend.api.dependencies import get_firestore_service, get_gcs_service

from backend.models.project import Project
from backend.models.job import Job, JobStatus


class MockFirestoreService:
    def __init__(self):
        self.projects = {}
        self.jobs = {}
        self.users = {"test_user": {"uid": "test_user", "credits_balance": 100}}

    async def get_project(self, project_id: str):
        return self.projects.get(project_id)

    async def create_project(self, owner_uid: str, data):
        from backend.core.dynamic import DynamicSignatureFactory, SchemaValidationError
        try:
            DynamicSignatureFactory.validate_schema(data.schema_definition)
        except SchemaValidationError as e:
            raise e

        import hashlib
        project_id = f"proj_{secrets.token_hex(4)}"
        plaintext_key = f"sk_proj_{secrets.token_hex(16)}"
        hashed_key = hashlib.sha256(plaintext_key.encode()).hexdigest()
        now = datetime.now(timezone.utc)
        project = Project(
            id=project_id,
            owner_uid=owner_uid,
            name=data.name,
            api_key=hashed_key,
            schema_definition=data.schema_definition,
            created_at=now,
            updated_at=now,
        )
        self.projects[project.id] = project
        return project, plaintext_key

    async def create_job(self, project_id: str, data):
        if project_id not in self.projects:
            raise ValueError("Project not found")
        job_id = f"job_{secrets.token_hex(4)}"
        now = datetime.now(timezone.utc)
        job = Job(
            id=job_id,
            project_id=project_id,
            type=data.type,
            status=JobStatus.QUEUED,
            config=data.config,
            client_request_id=getattr(data, 'client_request_id', None),
            created_at=now,
        )
        self.jobs[job.id] = job
        return job

    async def find_existing_job(self, project_id: str, client_request_id: str):
        for j in self.jobs.values():
            if j.project_id == project_id and getattr(j, 'client_request_id', None) == client_request_id:
                if j.status in [JobStatus.QUEUED, JobStatus.RUNNING]:
                    return j
        return None

    async def get_job(self, project_id: str, job_id: str):
        return self.jobs.get(job_id)

    async def list_jobs(self, project_id: str, limit=50, offset=0):
        return [j for j in self.jobs.values() if j.project_id == project_id]

    async def update_job_status(self, project_id, job_id, status, result=None, error=None):
        if job_id in self.jobs:
            job = self.jobs[job_id]
            job.status = status

    async def list_projects(self, owner_uid: str, limit=50, offset=0):
        return [p for p in self.projects.values() if p.owner_uid == owner_uid]

    async def get_project_by_api_key(self, api_key: str):
        import hashlib
        hashed = hashlib.sha256(api_key.encode()).hexdigest()
        for p in self.projects.values():
            if p.api_key == hashed:
                return p
        return None

    async def get_user(self, uid: str):
        return self.users.get(uid)

    async def deduct_credits(self, uid: str, amount: int):
        user = self.users.get(uid)
        if not user:
            raise ValueError("User not found")
        if user["credits_balance"] < amount:
            raise ValueError("Insufficient credits")
        user["credits_balance"] -= amount
        return user["credits_balance"]


class MockGCSService:
    def __init__(self):
        self.files = {}

    async def upload_file(self, destination_blob_name: str, content: bytes, content_type: str = "application/json"):
        self.files[destination_blob_name] = content
        return destination_blob_name

    async def download_file(self, source_blob_name: str):
        if source_blob_name in self.files:
            return self.files[source_blob_name]
        raise ValueError("File not found")

    async def delete_file(self, blob_name: str):
        if blob_name in self.files:
            del self.files[blob_name]

    async def check_bucket(self) -> bool:
        return True


@pytest.fixture
def mock_firestore():
    return MockFirestoreService()

@pytest.fixture
def mock_gcs():
    return MockGCSService()

@pytest.fixture
def client(mock_firestore, mock_gcs):
    app.dependency_overrides[get_firestore_service] = lambda: mock_firestore
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs
    app.dependency_overrides[get_current_user_uid] = lambda: "test_user"

    with TestClient(app) as c:
        yield c

    app.dependency_overrides = {}


class TestScenario1_HappyPath:

    def test_complete_flow(self, client, mock_firestore, mock_gcs):
        schema = {
            "inputs": [{"name": "q", "type": "str", "desc": "Question"}],
            "outputs": [{"name": "a", "type": "str", "desc": "Answer"}],
        }
        res = client.post("/api/projects/", json={"name": "Integration Project", "schema_definition": schema})
        assert res.status_code == 200, res.text
        project_data = res.json()

        project_id = project_data["id"]
        api_key = project_data["api_key"]

        assert project_id is not None
        assert api_key.startswith("sk_proj_")

        res = client.post(
            f"/api/projects/{project_id}/jobs/",
            json={"type": "data_gen", "config": {"num_examples": 10}},
        )
        assert res.status_code == 200, res.text
        job_data = res.json()
        job_id = job_data["id"]

        res = client.get(f"/api/projects/{project_id}/jobs/{job_id}")
        assert res.json()["status"] in ["queued", "running", "completed", "failed"]

        mock_firestore.jobs[job_id].status = "completed"

        res = client.post(
            f"/api/projects/{project_id}/jobs/",
            json={"type": "optimization", "config": {"student_model": "gpt-4o-mini"}},
        )
        assert res.status_code == 200, res.text

        headers = {"X-API-Key": api_key}

        with patch("backend.api.runtime.RuntimeInvoker") as MockInvoker:
            mock_instance = MockInvoker.return_value

            async def async_invoke(*args, **kwargs):
                return {"a": "Predicted Answer"}

            mock_instance.invoke.side_effect = async_invoke

            res = client.post("/api/runtime/invoke", headers=headers, json={"inputs": {"q": "What is integration?"}})

            assert res.status_code == 200, res.text
            assert res.json()["a"] == "Predicted Answer"


class TestScenario2_ChaosPath:

    def test_invalid_schema(self, client):
        schema = {"inputs": [{"name": "q", "type": "INVALID_TYPE", "desc": "d"}], "outputs": []}
        res = client.post("/api/projects/", json={"name": "Bad Project", "schema_definition": schema})
        assert res.status_code == 400

    def test_missing_config(self, client):
        schema = {
            "inputs": [{"name": "q", "type": "str", "desc": "d"}],
            "outputs": [{"name": "a", "type": "str", "desc": "d"}],
        }
        res = client.post("/api/projects/", json={"name": "P", "schema_definition": schema})
        pid = res.json()["id"]

        res = client.post(f"/api/projects/{pid}/jobs/", json={"type": "data_gen"})
        assert res.status_code == 422

    def test_runtime_invalid_auth(self, client):
        res = client.post(
            "/api/runtime/invoke",
            headers={"X-API-Key": "invalid_key"},
            json={"inputs": {"q": "test"}},
        )
        assert res.status_code == 401


class TestScenario3_Security:

    def test_unauthorized_access_to_project(self, client, mock_firestore):
        p_id = "proj_user_1"
        now = datetime.now(timezone.utc)
        mock_firestore.projects[p_id] = Project(
            id=p_id,
            owner_uid="test_user",
            name="My Proj",
            api_key="k1",
            schema_definition={"inputs": [], "outputs": []},
            created_at=now,
            updated_at=now,
        )

        res = client.get(f"/api/projects/{p_id}")
        assert res.status_code == 200

        app.dependency_overrides[get_current_user_uid] = lambda: "hacker"

        res = client.get(f"/api/projects/{p_id}")
        assert res.status_code in [403, 404]

    def test_missing_auth_header(self):
        app.dependency_overrides.pop(get_current_user_uid, None)

        app.dependency_overrides[get_firestore_service] = lambda: MockFirestoreService()

        with TestClient(app) as c:
            res = c.get("/api/projects/")
            assert res.status_code in [401, 403]

    def test_health_includes_checks(self, client):
        res = client.get("/health")
        assert res.status_code == 200
        data = res.json()
        assert "checks" in data
        assert "timestamp" in data
