from datetime import datetime
from typing import Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    schema_definition: Dict[str, Any] = Field(..., description="Top level inputs/outputs")


class Project(BaseModel):
    id: str
    owner_uid: str
    name: str
    api_key: str
    schema_definition: Dict[str, Any]
    created_at: datetime
    updated_at: datetime
    status: str = "active"

    model_config = ConfigDict(from_attributes=True)


class ProjectResponse(Project):
    """Response model for project creation that includes the plaintext API key.

    The api_key field contains the plaintext key only when returned from creation.
    In all other contexts (list, get), the stored hash is returned.
    """
    pass
