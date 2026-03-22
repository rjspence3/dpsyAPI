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


def _verify_cloud_tasks_oidc(request: Request) -> bool:
    """
    Verify the OIDC token sent by Cloud Tasks in the Authorization header.

    Cloud Tasks is configured with an OIDC service account (see cloud_tasks.py).
    It sends a signed Bearer token that must be verified — the X-CloudTasks-TaskName
    header alone is informational metadata that any HTTP client can spoof.
    """
    if "X-CloudTasks-TaskName" not in request.headers:
        return False

    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        logger.warning("Cloud Tasks request missing OIDC Bearer token")
        return False

    token = auth_header[7:]

    try:
        import google.auth.transport.requests
        import google.oauth2.id_token

        http_request = google.auth.transport.requests.Request()
        audience = settings.CLOUD_TASKS_SERVICE_URL
        id_info = google.oauth2.id_token.verify_oauth2_token(token, http_request, audience=audience)

        expected_email = settings.CLOUD_TASKS_SERVICE_ACCOUNT
        if expected_email and id_info.get("email") != expected_email:
            logger.warning(
                f"Cloud Tasks OIDC email mismatch: expected {expected_email}, got {id_info.get('email')}"
            )
            return False

        return True

    except Exception as e:
        logger.warning(f"Cloud Tasks OIDC verification failed: {e}")
        return False


@router.post("/jobs/execute")
async def execute_job(
    body: JobExecuteRequest,
    request: Request,
    service: FirestoreService = Depends(get_firestore_service),
    gcs: GCSService = Depends(get_gcs_service),
):
    if settings.ENVIRONMENT == "production" and not _verify_cloud_tasks_oidc(request):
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
    if settings.ENVIRONMENT == "production" and not _verify_cloud_tasks_oidc(request):
        raise HTTPException(status_code=403, detail="Forbidden")

    recovered = await service.recover_stuck_jobs()
    logger.info(f"Recovered {recovered} stuck jobs")
    return {"recovered": recovered}
