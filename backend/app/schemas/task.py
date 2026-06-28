import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.models.task import TaskStatus


class TaskCreate(BaseModel):
    task_type: str = Field(min_length=3, max_length=100)
    payload: dict[str, Any]
    priority: int = Field(default=5, ge=1, le=10)
    max_retries: int = Field(default=3, ge=0, le=10)
    scheduled_at: datetime | None = None
    user_id: uuid.UUID | None = None

    @field_validator("scheduled_at")
    @classmethod
    def normalize_scheduled_at(cls, value: datetime | None) -> datetime | None:
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class TaskCreateResponse(BaseModel):
    task_id: uuid.UUID
    status: TaskStatus
    message: str


class TaskRead(BaseModel):
    task_id: uuid.UUID = Field(alias="id")
    task_type: str
    payload: dict[str, Any]
    status: TaskStatus
    retry_count: int
    max_retries: int
    scheduled_at: datetime | None
    created_at: datetime
    completed_at: datetime | None
    error_message: str | None

    model_config = {"from_attributes": True, "populate_by_name": True}


class MetricsResponse(BaseModel):
    tasks_created: int
    tasks_completed: int
    tasks_failed: int
    tasks_dead_letter: int
    avg_processing_time_ms: float
    active_workers: int
    queue_depth: int
