from fastapi import APIRouter, Depends, HTTPException
from typing import List
from backend.models.job import Job, JobCreate
from backend.services.firestore import FirestoreService
from backend.api.auth import get_current_user_uid
from backend.api.projects import get_firestore_service

router = APIRouter()

# Helper to verify project access?
# For MVP, we'll fetch project and check owner in the endpoint or trust the path if we don't cross-check (bad practice).
# Better: fetch project, check owner_uid == current_user.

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

@router.post("/{project_id}/jobs/", response_model=Job)
async def create_job(
    project_id: str,
    data: JobCreate,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service)
):
    """Create a new job for a project."""
    await verify_project_access(project_id, uid, service)
    job = await service.create_job(project_id, data)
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
