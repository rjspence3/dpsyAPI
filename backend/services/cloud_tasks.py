import json
import logging
from typing import Dict, Any

from google.cloud import tasks_v2
from google.protobuf import duration_pb2

from backend.core.config import settings

logger = logging.getLogger(__name__)


class CloudTasksService:
    def __init__(self, client: tasks_v2.CloudTasksAsyncClient | None = None):
        self.client = client or tasks_v2.CloudTasksAsyncClient()
        self.queue_path = self.client.queue_path(
            settings.GCP_PROJECT_ID,
            settings.CLOUD_TASKS_LOCATION,
            settings.CLOUD_TASKS_QUEUE,
        )

    async def enqueue_job(
        self,
        project_id: str,
        job_id: str,
        job_type: str,
        config: Dict[str, Any],
    ) -> str:
        payload = json.dumps({
            "project_id": project_id,
            "job_id": job_id,
            "job_type": job_type,
            "config": config,
        }).encode()

        task = {
            "http_request": {
                "http_method": tasks_v2.HttpMethod.POST,
                "url": f"{settings.CLOUD_TASKS_SERVICE_URL}/internal/jobs/execute",
                "headers": {"Content-Type": "application/json"},
                "body": payload,
                "oidc_token": {
                    "service_account_email": settings.CLOUD_TASKS_SERVICE_ACCOUNT,
                },
            },
            "dispatch_deadline": duration_pb2.Duration(
                seconds=settings.CLOUD_TASKS_DISPATCH_DEADLINE,
            ),
        }

        response = await self.client.create_task(
            parent=self.queue_path,
            task=task,
        )
        logger.info(f"Enqueued task for job {job_id}: {response.name}")
        return response.name
