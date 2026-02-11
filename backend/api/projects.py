from fastapi import APIRouter, Depends, HTTPException
from typing import List
from backend.models.project import Project, ProjectCreate
from backend.services.firestore import FirestoreService
from backend.api.auth import get_current_user_uid
from backend.core.dynamic import SchemaValidationError

router = APIRouter()

def get_firestore_service() -> FirestoreService:
    return FirestoreService()

@router.post("/", response_model=Project)
async def create_project(
    data: ProjectCreate,
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service)
):
    """Create a new project."""
    try:
        project = await service.create_project(owner_uid=uid, data=data)
        return project
    except SchemaValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(
            status_code=500,
            detail={"error": {"code": "INTERNAL_ERROR", "message": "Failed to create project"}}
        )

@router.get("/", response_model=List[Project])
async def list_projects(
    uid: str = Depends(get_current_user_uid),
    service: FirestoreService = Depends(get_firestore_service)
):
    """List all projects for the current user."""
    return await service.list_projects(owner_uid=uid)

@router.get("/{project_id}", response_model=Project)
async def get_project(
    project_id: str,
    uid: str = Depends(get_current_user_uid), # Should verify ownership!
    service: FirestoreService = Depends(get_firestore_service)
):
    """Get a specific project."""
    project = await service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Ownership Check
    if project.owner_uid != uid:
         raise HTTPException(status_code=403, detail="Not authorized to view this project")
         
    return project
