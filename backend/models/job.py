from enum import Enum
from datetime import datetime
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field, ConfigDict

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
    """Model for creating a new background job."""
    type: JobType
    config: Dict[str, Any] # e.g. {"teacher_model": "gpt-4", "num_examples": 100}

class Job(BaseModel):
    """Model representing a job in Firestore."""
    id: str
    project_id: str
    type: JobType
    status: JobStatus
    config: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    metrics: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
