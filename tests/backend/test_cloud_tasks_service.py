import pytest
import json
from unittest.mock import AsyncMock, Mock, patch
from google.cloud import tasks_v2


@pytest.mark.asyncio
class TestCloudTasksService:

    @pytest.fixture
    def mock_client(self):
        client = AsyncMock(spec=tasks_v2.CloudTasksAsyncClient)
        client.queue_path.return_value = "projects/test-project/locations/us-central1/queues/jobs"
        return client

    @pytest.fixture
    def service(self, mock_client):
        with patch("backend.services.cloud_tasks.settings") as mock_settings:
            mock_settings.GCP_PROJECT_ID = "test-project"
            mock_settings.CLOUD_TASKS_LOCATION = "us-central1"
            mock_settings.CLOUD_TASKS_QUEUE = "jobs"
            mock_settings.CLOUD_TASKS_SERVICE_URL = "https://api.example.com"
            mock_settings.CLOUD_TASKS_SERVICE_ACCOUNT = "sa@test.iam.gserviceaccount.com"
            mock_settings.CLOUD_TASKS_DISPATCH_DEADLINE = 1800

            from backend.services.cloud_tasks import CloudTasksService
            svc = CloudTasksService(client=mock_client)
            yield svc

    async def test_enqueue_job_creates_task(self, service, mock_client):
        mock_response = Mock()
        mock_response.name = "projects/test-project/locations/us-central1/queues/jobs/tasks/12345"
        mock_client.create_task.return_value = mock_response

        task_name = await service.enqueue_job(
            project_id="proj_1",
            job_id="job_1",
            job_type="data_gen",
            config={"num_examples": 10},
        )

        assert task_name == mock_response.name
        mock_client.create_task.assert_called_once()

    async def test_enqueue_job_sends_correct_payload(self, service, mock_client):
        mock_response = Mock()
        mock_response.name = "tasks/12345"
        mock_client.create_task.return_value = mock_response

        await service.enqueue_job(
            project_id="proj_1",
            job_id="job_1",
            job_type="data_gen",
            config={"num_examples": 5},
        )

        call_kwargs = mock_client.create_task.call_args[1]
        assert call_kwargs["parent"] == "projects/test-project/locations/us-central1/queues/jobs"
        task = call_kwargs["task"]
        body = json.loads(task["http_request"]["body"])
        assert body["project_id"] == "proj_1"
        assert body["job_id"] == "job_1"
        assert body["job_type"] == "data_gen"
        assert body["config"]["num_examples"] == 5

    async def test_enqueue_job_uses_oidc_token(self, service, mock_client):
        mock_response = Mock()
        mock_response.name = "tasks/12345"
        mock_client.create_task.return_value = mock_response

        await service.enqueue_job("proj_1", "job_1", "data_gen", {})

        task = mock_client.create_task.call_args[1]["task"]
        oidc = task["http_request"]["oidc_token"]
        assert oidc["service_account_email"] == "sa@test.iam.gserviceaccount.com"

    async def test_enqueue_job_targets_execute_endpoint(self, service, mock_client):
        mock_response = Mock()
        mock_response.name = "tasks/12345"
        mock_client.create_task.return_value = mock_response

        await service.enqueue_job("proj_1", "job_1", "data_gen", {})

        task = mock_client.create_task.call_args[1]["task"]
        assert task["http_request"]["url"] == "https://api.example.com/internal/jobs/execute"

    async def test_enqueue_job_sets_dispatch_deadline(self, service, mock_client):
        mock_response = Mock()
        mock_response.name = "tasks/12345"
        mock_client.create_task.return_value = mock_response

        await service.enqueue_job("proj_1", "job_1", "data_gen", {})

        task = mock_client.create_task.call_args[1]["task"]
        assert task["dispatch_deadline"].seconds == 1800

    async def test_enqueue_job_sets_content_type_header(self, service, mock_client):
        mock_response = Mock()
        mock_response.name = "tasks/12345"
        mock_client.create_task.return_value = mock_response

        await service.enqueue_job("proj_1", "job_1", "data_gen", {})

        task = mock_client.create_task.call_args[1]["task"]
        assert task["http_request"]["headers"]["Content-Type"] == "application/json"
