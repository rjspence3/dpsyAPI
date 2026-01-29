from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, ConfigDict

class ProjectCreate(BaseModel):
    """Model for creating a new project."""
    name: str = Field(..., min_length=1, max_length=100)
    schema_definition: Dict[str, Any] = Field(..., description="Top level inputs/outputs")

class Project(BaseModel):
    """Model representing a project in Firestore."""
    id: str
    owner_uid: str
    name: str
    api_key: str
    schema_definition: Dict[str, Any] # stores inputs/outputs schema
    created_at: datetime
    updated_at: datetime
    status: str = "active"

    model_config = ConfigDict(from_attributes=True)
