from enum import Enum
from datetime import datetime
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field, ConfigDict, field_validator


class JobType(str, Enum):
    DATA_GEN = "data_gen"
    TRAINING = "training"
    OPTIMIZATION = "optimization"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobCreate(BaseModel):
    type: JobType
    config: Dict[str, Any]
    client_request_id: Optional[str] = Field(None, max_length=128)

    @field_validator("config")
    @classmethod
    def validate_config(cls, v):
        num_examples = v.get("num_examples")
        if num_examples is not None and num_examples > 500:
            raise ValueError(f"num_examples must not exceed 500, got {num_examples}")
        return v


class Job(BaseModel):
    id: str
    project_id: str
    type: JobType
    status: JobStatus
    config: Dict[str, Any]
    client_request_id: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    metrics: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
