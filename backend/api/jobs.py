import asyncio
import logging
import os
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from typing import List
from backend.models.job import Job, JobCreate, JobType, JobStatus
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.core.generator import DataGenerator
from backend.core.compiler import AgentOptimizer
from backend.api.auth import get_current_user_uid
from backend.api.projects import get_firestore_service

logger = logging.getLogger(__name__)

router = APIRouter()

def get_gcs_service() -> GCSService:
    bucket = os.getenv("GCS_BUCKET_NAME", "dpsy-dev-bucket")
    return GCSService(bucket_name=bucket)

async def verify_project_access(
    project_id: str,
    uid: str,
    service: FirestoreService
):
    project = await service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.owner_uid != uid:
        raise HTTPException(status_code=403, detail="Not authorized")
    return project

async def run_job(project_id: str, job_id: str, job_type: JobType, config: dict):
    service = FirestoreService()
    gcs = get_gcs_service()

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
                result={"dataset_url": dataset_url, "num_examples": len(data)}
            )

        elif job_type == JobType.OPTIMIZATION:
            optimizer = AgentOptimizer(gcs_service=gcs)
            result = await asyncio.to_thread(
                optimizer.compile, project, config.get("train_data", []), config
            )
            artifact_url = await optimizer.save_compiled_artifact(project_id, result["compiled_program"])
            await service.update_job_status(
                project_id, job_id, JobStatus.COMPLETED,
                result={"artifact_url": artifact_url, "optimizer": config.get("optimizer", "bootstrap_few_shot")}
            )

        else:
            await service.update_job_status(
                project_id, job_id, JobStatus.FAILED,
                error=f"Unsupported job type: {job_type}"
            )

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}", exc_info=True)
        try:
            await service.update_job_status(
                project_id, job_id, JobStatus.FAILED,
                error=f"{type(e).__name__}: {e}"
            )
        except Exception:
            logger.error(f"Failed to update job {job_id} status to FAILED", exc_info=True)

@router.post("/{project_id}/jobs/", response_model=Job)
async def create_job(
    project_id: str,
    data: JobCreate,
    background_tasks: BackgroundTasks,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service)
):
    """Create a new job for a project and start execution."""
    await verify_project_access(project_id, uid, service)
    job = await service.create_job(project_id, data)
    background_tasks.add_task(run_job, project_id, job.id, data.type, data.config)
    return job

@router.get("/{project_id}/jobs/", response_model=List[Job])
async def list_jobs(
    project_id: str,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service)
):
    """List all jobs for a project."""
    await verify_project_access(project_id, uid, service)
    return await service.list_jobs(project_id)

@router.get("/{project_id}/jobs/{job_id}", response_model=Job)
async def get_job(
    project_id: str,
    job_id: str,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service)
):
    """Get a specific job."""
    await verify_project_access(project_id, uid, service)
    job = await service.get_job(project_id, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
