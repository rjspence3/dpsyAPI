import logging
from fastapi import APIRouter, Depends, HTTPException, Header
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, field_validator
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.core.runtime import RuntimeInvoker
from backend.api.dependencies import get_firestore_service, get_gcs_service

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_INPUT_KEYS = 20
MAX_VALUE_LENGTH = 10_000

SCHEMA_TYPE_MAP = {
    "str": str,
    "int": (int, float),
    "float": (int, float),
    "bool": bool,
}


class InvokeRequest(BaseModel):
    inputs: Dict[str, Any]

    @field_validator("inputs")
    @classmethod
    def validate_inputs(cls, v):
        if not v:
            raise ValueError("inputs must not be empty")
        if len(v) > MAX_INPUT_KEYS:
            raise ValueError(f"inputs must not exceed {MAX_INPUT_KEYS} keys")
        for key, value in v.items():
            if isinstance(value, str) and len(value) > MAX_VALUE_LENGTH:
                raise ValueError(f"Input value for '{key}' exceeds maximum length of {MAX_VALUE_LENGTH}")
        return v


def validate_inputs_against_schema(inputs: Dict[str, Any], schema: Dict[str, Any]):
    schema_inputs = schema.get("inputs", [])
    if not schema_inputs:
        return

    expected_names = {field["name"] for field in schema_inputs}
    provided_names = set(inputs.keys())

    missing = expected_names - provided_names
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Missing required input fields: {', '.join(sorted(missing))}",
        )

    unexpected = provided_names - expected_names
    if unexpected:
        raise HTTPException(
            status_code=422,
            detail=f"Unexpected input fields: {', '.join(sorted(unexpected))}",
        )

    field_types = {field["name"]: field.get("type", "str") for field in schema_inputs}
    for name, value in inputs.items():
        expected_type = field_types.get(name, "str")
        python_types = SCHEMA_TYPE_MAP.get(expected_type)
        if python_types and value is not None and not isinstance(value, python_types):
            raise HTTPException(
                status_code=422,
                detail=f"Field '{name}' expected type '{expected_type}', got '{type(value).__name__}'",
            )


def get_runtime_invoker(
    firestore_service: FirestoreService = Depends(get_firestore_service),
    gcs_service: GCSService = Depends(get_gcs_service),
) -> RuntimeInvoker:
    return RuntimeInvoker(firestore_service, gcs_service)


@router.post("/invoke")
async def invoke_project(
    request: InvokeRequest,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    service: FirestoreService = Depends(get_firestore_service),
    invoker: RuntimeInvoker = Depends(get_runtime_invoker),
):
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing API Key")

    project = await service.get_project_by_api_key(x_api_key)
    if not project:
        raise HTTPException(status_code=401, detail="Invalid API Key")

    schema = project.get("schema_definition") if isinstance(project, dict) else getattr(project, "schema_definition", None)
    if schema:
        validate_inputs_against_schema(request.inputs, schema)

    try:
        result = await invoker.invoke(project, request.inputs)
        return result
    except Exception:
        logger.exception("Invocation failed")
        raise HTTPException(
            status_code=500,
            detail={"error": {"code": "INTERNAL_ERROR", "message": "Invocation failed"}},
        )
