import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List
from backend.models.project import Project, ProjectCreate, ProjectResponse
from backend.services.firestore import FirestoreService
from backend.api.auth import get_current_user_uid
from backend.api.dependencies import get_firestore_service
from backend.core.dynamic import SchemaValidationError
from backend.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/", response_model=ProjectResponse)
async def create_project(
    data: ProjectCreate,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service),
):
    try:
        project, plaintext_key = await service.create_project(owner_uid=uid, data=data)
        return ProjectResponse(
            id=project.id,
            owner_uid=project.owner_uid,
            name=project.name,
            api_key=plaintext_key,
            schema_definition=project.schema_definition,
            created_at=project.created_at,
            updated_at=project.updated_at,
            status=project.status,
        )
    except SchemaValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("Failed to create project")
        raise HTTPException(
            status_code=500,
            detail={"error": {"code": "INTERNAL_ERROR", "message": "Failed to create project"}},
        )


@router.get("/", response_model=List[Project])
async def list_projects(
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service),
    limit: int = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await service.list_projects(owner_uid=uid, limit=limit, offset=offset)


@router.get("/{project_id}", response_model=Project)
async def get_project(
    project_id: str,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service),
):
    project = await service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if project.owner_uid != uid:
        raise HTTPException(status_code=403, detail="Not authorized to view this project")

    return project
