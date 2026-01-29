import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime
import json

from backend.main import app
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
# Import the actual dependency functions used in routes
from backend.api.auth import get_current_user_uid
from backend.api.projects import get_firestore_service
from backend.api.runtime import get_gcs_service

from backend.models.project import Project
from backend.models.job import Job

# --- Mocks & Fixtures ---

class MockFirestoreService:
    def __init__(self):
        self.projects = {}
        self.jobs = {}
        self.users = {"test_user": {"uid": "test_user", "credits_balance": 100}}

    async def get_project(self, project_id: str):
        return self.projects.get(project_id)

    async def create_project(self, owner_uid: str, data: any) -> Project:
        # Validate schema first (Critical for Chaos Path test)
        from backend.core.dynamic import DynamicSignatureFactory, SchemaValidationError
        try:
            DynamicSignatureFactory.validate_schema(data.schema_definition)
        except SchemaValidationError as e:
            raise e # Mock service should raise this, controller catches it.

        import secrets
        project_id = f"proj_{secrets.token_hex(4)}"
        api_key = f"sk_proj_{secrets.token_hex(16)}"
        now = datetime.utcnow()
        project = Project(
            id=project_id,
            owner_uid=owner_uid,
            name=data.name,
            api_key=api_key,
            schema_definition=data.schema_definition,
            created_at=now,
            updated_at=now
        )
        self.projects[project.id] = project
        return project

    async def create_job(self, project_id: str, data: any) -> Job:
        if project_id not in self.projects:
            raise ValueError("Project not found")
        import secrets
        job_id = f"job_{secrets.token_hex(4)}"
        now = datetime.utcnow()
        # Ensure status is queued
        from backend.models.job import JobStatus
        job = Job(
            id=job_id,
            project_id=project_id,
            type=data.type,
            status=JobStatus.QUEUED,
            config=data.config,
            created_at=now
        )
        self.jobs[job.id] = job
        return job

    async def get_job(self, project_id: str, job_id: str):
        return self.jobs.get(job_id)

    async def list_jobs(self, project_id: str):
        return [j for j in self.jobs.values() if j.project_id == project_id]

    async def update_job_status(self, project_id: str, job_id: str, status: str, result_url: str = None, metrics: dict = None, error: dict = None):
        if job_id in self.jobs:
            job = self.jobs[job_id]
            job.status = status
            if result_url: job.result_url = result_url
            if metrics: job.metrics = metrics
            if error: job.error = error
            self.jobs[job_id] = job

    async def list_projects(self, owner_uid: str):
        return [p for p in self.projects.values() if p.owner_uid == owner_uid]

    async def get_project_by_api_key(self, api_key: str):
        for p in self.projects.values():
            if p.api_key == api_key:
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
        return f"gs://mock-bucket/{destination_blob_name}"

    async def download_file(self, source_blob_name: str):
        if source_blob_name in self.files:
            return self.files[source_blob_name]
        raise ValueError("File not found")
    
    async def delete_file(self, blob_name: str):
        if blob_name in self.files:
            del self.files[blob_name]

@pytest.fixture
def mock_firestore():
    return MockFirestoreService()

@pytest.fixture
def mock_gcs():
    return MockGCSService()

@pytest.fixture
def client(mock_firestore, mock_gcs):
    # Override dependencies using the FUNCTION keys
    app.dependency_overrides[get_firestore_service] = lambda: mock_firestore
    app.dependency_overrides[get_gcs_service] = lambda: mock_gcs
    app.dependency_overrides[get_current_user_uid] = lambda: "test_user"
    
    with TestClient(app) as c:
        yield c
    
    app.dependency_overrides = {}

# --- Integration Tests ---

class TestScenario1_HappyPath:
    """Verifies the complete lifecycle: Project -> Data Gen -> Optimize -> Invoke."""
    
    def test_complete_flow(self, client, mock_firestore, mock_gcs):
        # 1. Create Project
        schema = {
            "inputs": [{"name": "q", "type": "str", "desc": "Question"}],
            "outputs": [{"name": "a", "type": "str", "desc": "Answer"}]
        }
        res = client.post("/api/projects/", json={"name": "Integration Project", "schema_definition": schema})
        assert res.status_code == 200, res.text
        project_data = res.json() # Direct response model is Project
        # Wait, create_project returns Project model.
        # Check if wrapped in "data" or direct.
        # api/projects.py returns `project`. logic returns Project Pydantic model.
        # FastAPI usually returns JSON. If `response_model=Project`, it returns the dict.
        # But Phase 3 walkthrough examples showed `{"data": ...}`?
        # Let's check `backend/main.py` or response structure.
        # `backend/api/projects.py` -> returns project directly.
        # So it's NOT wrapped in data unless a middleware does it.
        # Checking implementation plan examples... they had "data".
        # But the code `return project` in `backend/api/projects.py` 
        # implies DIRECT return of the object.
        # FastAPI default is direct.
        # Unless I added a middleware/response wrapper? I don't recall adding one.
        # I'll assume direct access first, or check `res.json()`.
        
        # Adjusting expectations to direct return based on code I see in api/projects.py
        project_id = project_data["id"]
        api_key = project_data["api_key"]
        
        assert project_id is not None
        assert api_key.startswith("sk_proj_")
        
        # 2. Trigger Data Generation
        res = client.post(f"/api/projects/{project_id}/jobs/", json={"type": "data_gen", "config": {"num_examples": 10}})
        # Note: JobCreate expects `config` dict, or flat?
        # Let's check `backend/models/job.py`.
        # backend/models/job.py: JobCreate(type: str, config: Dict[str, Any])
        # So json should be {"type": "data_gen", "config": {"num_examples": 10}}
        
        assert res.status_code == 200, res.text
        job_data = res.json()
        job_id = job_data["id"]
        
        # Verify Job Created
        res = client.get(f"/api/projects/{project_id}/jobs/{job_id}")
        assert res.json()["status"] in ["queued", "running", "completed"]
        
        # Simulate Worker Execution for Data Gen
        # Update mock state
        mock_firestore.jobs[job_id].status = "completed"
        mock_firestore.jobs[job_id].metrics = {"examples_generated": 10}
        
        # Mock the dataset artifact in GCS
        dataset_path = f"datasets/{project_id}/{job_id}.json"
        # Actual DataGenerator uses .jsonl for save_dataset in generator.py
        # But let's just make sure RuntimeInvoker or others don't crash.
        # DataGen output is usually irrelevant for Runtime, only for Optimizer.
        mock_gcs.files[dataset_path] = json.dumps([{"q": "test", "a": "test"}]).encode()
        
        # 3. Trigger Optimization
        res = client.post(f"/api/projects/{project_id}/jobs/", json={"type": "optimization", "config": {"student_model": "gpt-4o-mini"}})
        assert res.status_code == 200, res.text
        opt_job_id = res.json()["id"]
        
        # Simulate Worker Execution
        mock_firestore.jobs[opt_job_id].status = "completed"
        mock_firestore.jobs[opt_job_id].metrics = {"accuracy": 95.0, "cost_savings_ratio": 10.0}
        
        # Mock compiled artifact
        compiled_path = f"artifacts/{project_id}/compiled_latest.json"
        mock_gcs.files[compiled_path] = json.dumps({"program": "mock_compiled_program"}).encode()
        
        # 4. Runtime Invoke
        headers = {"X-API-Key": api_key}
        
        # Mock RuntimeInvoker.invoke
        with patch("backend.api.runtime.RuntimeInvoker") as MockInvoker:
            mock_instance = MockInvoker.return_value
            mock_instance.invoke = MagicMock(return_value={"a": "Predicted Answer"}) # Mock async?
            # Creating an async mock behavior
            async def async_invoke(*args, **kwargs):
                return {"a": "Predicted Answer"}
            mock_instance.invoke.side_effect = async_invoke
            
            # Note: `backend.api.runtime.RuntimeInvoker` is imported in `backend/api/runtime.py`.
            # If `backend.api.runtime` does `from backend.core.runtime import RuntimeInvoker`,
            # we must patch `backend.api.runtime.RuntimeInvoker` OR `backend.core.runtime.RuntimeInvoker` depending on import usage.
            # backend/api/runtime.py: `from backend.core.runtime import RuntimeInvoker`
            # So patching `backend.core.runtime.RuntimeInvoker` is safest, OR `backend.api.runtime.RuntimeInvoker`.
            
            res = client.post("/api/runtime/invoke", headers=headers, json={"inputs": {"q": "What is integration?"}})
            # Note: InvokeRequest(inputs: Dict) -> json={"inputs": ...}
            
            assert res.status_code == 200, res.text
            assert res.json()["a"] == "Predicted Answer"


class TestScenario2_ChaosPath:
    """Verifies error handling and failure modes."""
    
    def test_invalid_schema(self, client):
        # Invalid type
        schema = {"inputs": [{"name": "q", "type": "INVALID_TYPE", "desc": "d"}], "outputs": []}
        res = client.post("/api/projects/", json={"name": "Bad Project", "schema_definition": schema})
        assert res.status_code == 400 # SchemaValidationError -> 400
        
    def test_missing_config(self, client):
        # Create valid project
        schema = {"inputs": [{"name": "q", "type": "str", "desc": "d"}], "outputs": [{"name": "a", "type": "str", "desc": "d"}]}
        res = client.post("/api/projects/", json={"name": "P", "schema_definition": schema})
        pid = res.json()["id"]
        
        # Try to run job with missing config (if required)
        # JobCreate requires config. Pydantic validation -> 422
        res = client.post(f"/api/projects/{pid}/jobs/", json={"type": "data_gen"})
        assert res.status_code == 422

    def test_runtime_invalid_auth(self, client):
        res = client.post("/api/runtime/invoke", headers={"X-API-Key": "invalid_key"}, json={"inputs": {"q": "test"}})
        assert res.status_code == 401


class TestScenario3_Security:
    """Verifies isolation and auth."""
    
    def test_unauthorized_access_to_project(self, client, mock_firestore):
        # Create project as "test_user"
        p_id = "proj_user_1"
        now = datetime.utcnow()
        mock_firestore.projects[p_id] = Project(
            id=p_id, 
            owner_uid="test_user", 
            name="My Proj", 
            api_key="k1", 
            schema_definition={"inputs":[], "outputs":[]},
            created_at=now,
            updated_at=now
        )
        
        # Verify access allowed
        res = client.get(f"/api/projects/{p_id}")
        assert res.status_code == 200
        
        # Change current user to "hacker"
        app.dependency_overrides[get_current_user_uid] = lambda: "hacker"
        
        # Verify access denied (403 or 404)
        res = client.get(f"/api/projects/{p_id}")
        assert res.status_code in [403, 404]
        
    def test_missing_auth_header(self):
        # We need a client without the auth override
        # We can just manually remove the auth override for this test
        # but keep service overrides
        
        app.dependency_overrides[get_current_user_uid] = None 
        # Setting to None might not revert to original Depends, but remove it? 
        # `del app.dependency_overrides[key]` is better.
        del app.dependency_overrides[get_current_user_uid]
        
        from backend.api.projects import get_firestore_service
        # Ensure service overrides still present
        app.dependency_overrides[get_firestore_service] = lambda: MockFirestoreService()

        with TestClient(app) as c:
            res = c.get("/api/projects/")
            # Should be 403/401
            assert res.status_code in [401, 403]

