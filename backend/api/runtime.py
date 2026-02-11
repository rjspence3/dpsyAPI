from fastapi import APIRouter, Depends, HTTPException, Header
from typing import Dict, Any, Optional
from pydantic import BaseModel
from backend.services.firestore import FirestoreService
from backend.core.runtime import RuntimeInvoker
from backend.api.projects import get_firestore_service

router = APIRouter()

class InvokeRequest(BaseModel):
    inputs: Dict[str, Any]

from backend.services.gcs import GCSService

def get_gcs_service() -> GCSService:
    # Need bucket name from env
    import os
    bucket = os.getenv("GCS_BUCKET_NAME", "dpsy-dev-bucket")
    return GCSService(bucket_name=bucket)

def get_runtime_invoker(
    firestore_service: FirestoreService = Depends(get_firestore_service),
    gcs_service: GCSService = Depends(get_gcs_service)
) -> RuntimeInvoker:
    return RuntimeInvoker(firestore_service, gcs_service)

@router.post("/invoke")
async def invoke_project(
    request: InvokeRequest,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    service: FirestoreService = Depends(get_firestore_service),
    invoker: RuntimeInvoker = Depends(get_runtime_invoker)
):
    """
    Invoke a project's active program.
    Authentication via X-API-Key header.
    """
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing API Key")

    project = await service.get_project_by_api_key(x_api_key)
    if not project:
        raise HTTPException(status_code=401, detail="Invalid API Key")
        
    try:
        result = await invoker.invoke(project, request.inputs)
        return result
    except Exception:
        raise HTTPException(
            status_code=500,
            detail={"error": {"code": "INTERNAL_ERROR", "message": "Invocation failed"}}
        )
