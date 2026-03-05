import asyncio
import logging
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from typing import List
from backend.models.job import Job, JobCreate, JobType, JobStatus
from backend.services.firestore import FirestoreService, InsufficientCreditsError
from backend.services.gcs import GCSService
from backend.services.cloud_tasks import CloudTasksService
from backend.core.generator import DataGenerator
from backend.core.compiler import AgentOptimizer
from backend.api.auth import get_current_user_uid
from backend.api.dependencies import get_firestore_service, get_gcs_service, get_cloud_tasks_service

logger = logging.getLogger(__name__)

router = APIRouter()

JOB_CREDIT_COSTS = {
    JobType.DATA_GEN: 10,
    JobType.OPTIMIZATION: 50,
    JobType.TRAINING: 50,
}


async def verify_project_access(project_id: str, uid: str, service: FirestoreService):
    project = await service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.owner_uid != uid:
        raise HTTPException(status_code=403, detail="Not authorized")
    return project


async def run_job(project_id: str, job_id: str, job_type: JobType, config: dict, service: FirestoreService, gcs: GCSService):
    existing = await service.get_job(project_id, job_id)
    if existing and existing.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
        logger.info(f"Job {job_id} already {existing.status.value}, skipping")
        return

    try:
        await service.update_job_status(project_id, job_id, JobStatus.RUNNING)
        project = await service.get_project(project_id)

        if not project:
            raise ValueError(f"Project {project_id} not found")

        if job_type == JobType.DATA_GEN:
            generator = DataGenerator(gcs_service=gcs)
            data = await asyncio.to_thread(generator.generate_dataset, project, config)
            dataset_url = await generator.save_dataset(project_id, data)
            await service.update_job_status(
                project_id, job_id, JobStatus.COMPLETED,
                result={"dataset_url": dataset_url, "num_examples": len(data)},
            )

        elif job_type == JobType.OPTIMIZATION:
            optimizer = AgentOptimizer(gcs_service=gcs)
            result = await asyncio.to_thread(
                optimizer.compile, project, config.get("train_data", []), config,
            )
            artifact_url = await optimizer.save_compiled_artifact(project_id, result["compiled_program"])
            await service.update_job_status(
                project_id, job_id, JobStatus.COMPLETED,
                result={"artifact_url": artifact_url, "optimizer": config.get("optimizer", "bootstrap_few_shot")},
            )

        else:
            await service.update_job_status(
                project_id, job_id, JobStatus.FAILED,
                error=f"Unsupported job type: {job_type}",
            )
            return

        # Deduct credits on successful completion
        try:
            cost = JOB_CREDIT_COSTS.get(job_type, 0)
            if cost > 0 and existing:
                owner_uid = project.owner_uid
                await service.deduct_credits(owner_uid, cost)
                logger.info(f"Deducted {cost} credits from {owner_uid} for job {job_id}")
        except Exception:
            logger.warning(f"Credit deduction failed for job {job_id}, non-fatal", exc_info=True)

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}", exc_info=True)
        try:
            await service.update_job_status(
                project_id, job_id, JobStatus.FAILED,
                error=f"{type(e).__name__}: {e}",
            )
        except Exception:
            logger.error(f"Failed to update job {job_id} status to FAILED", exc_info=True)


async def _resolve_signed_urls(job: Job, gcs: GCSService) -> Job:
    if not job.result:
        return job

    result = dict(job.result)
    for key in ("dataset_url", "artifact_url"):
        value = result.get(key)
        if value and not value.startswith("http"):
            try:
                result[key] = await gcs.generate_signed_url(value)
            except Exception:
                logger.warning(f"Failed to generate signed URL for {key}={value}")

    job = job.model_copy(update={"result": result})
    return job


@router.post("/{project_id}/jobs/", response_model=Job)
async def create_job(
    project_id: str,
    data: JobCreate,
    background_tasks: BackgroundTasks,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service),
    gcs: GCSService = Depends(get_gcs_service),
    cloud_tasks: CloudTasksService | None = Depends(get_cloud_tasks_service),
):
    project = await verify_project_access(project_id, uid, service)

    if data.client_request_id:
        existing = await service.find_existing_job(project_id, data.client_request_id)
        if existing:
            return existing

    cost = JOB_CREDIT_COSTS.get(data.type, 0)
    if cost > 0:
        user = await service.get_user(uid)
        if not user or user.get("credits_balance", 0) < cost:
            raise HTTPException(
                status_code=402,
                detail=f"Insufficient credits. Required: {cost}, available: {user.get('credits_balance', 0) if user else 0}",
            )

    job = await service.create_job(project_id, data)

    if cloud_tasks:
        await cloud_tasks.enqueue_job(project_id, job.id, data.type.value, data.config)
    else:
        background_tasks.add_task(run_job, project_id, job.id, data.type, data.config, service, gcs)

    return job


@router.get("/{project_id}/jobs/", response_model=List[Job])
async def list_jobs(
    project_id: str,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service),
    limit: int = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    await verify_project_access(project_id, uid, service)
    return await service.list_jobs(project_id, limit=limit, offset=offset)


@router.get("/{project_id}/jobs/{job_id}", response_model=Job)
async def get_job(
    project_id: str,
    job_id: str,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service),
    gcs: GCSService = Depends(get_gcs_service),
):
    await verify_project_access(project_id, uid, service)
    job = await service.get_job(project_id, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return await _resolve_signed_urls(job, gcs)
