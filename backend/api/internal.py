import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from typing import Dict, Any

from backend.core.config import settings
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.api.dependencies import get_firestore_service, get_gcs_service
from backend.api.jobs import run_job
from backend.models.job import JobType

logger = logging.getLogger(__name__)

router = APIRouter()


class JobExecuteRequest(BaseModel):
    project_id: str
    job_id: str
    job_type: str
    config: Dict[str, Any]


def _is_cloud_tasks_request(request: Request) -> bool:
    return "X-CloudTasks-TaskName" in request.headers


@router.post("/jobs/execute")
async def execute_job(
    body: JobExecuteRequest,
    request: Request,
    service: FirestoreService = Depends(get_firestore_service),
    gcs: GCSService = Depends(get_gcs_service),
):
    if settings.ENVIRONMENT == "production" and not _is_cloud_tasks_request(request):
        raise HTTPException(status_code=403, detail="Forbidden")

    try:
        job_type = JobType(body.job_type)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid job type: {body.job_type}")

    await run_job(body.project_id, body.job_id, job_type, body.config, service, gcs)
    return {"status": "ok"}


@router.post("/jobs/recover")
async def recover_stuck_jobs(
    request: Request,
    service: FirestoreService = Depends(get_firestore_service),
):
    if settings.ENVIRONMENT == "production" and not _is_cloud_tasks_request(request):
        raise HTTPException(status_code=403, detail="Forbidden")

    recovered = await service.recover_stuck_jobs()
    logger.info(f"Recovered {recovered} stuck jobs")
    return {"recovered": recovered}
