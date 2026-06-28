import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_redis_service, require_api_key
from app.db.session import get_db
from app.models.task import TaskStatus
from app.repositories.tasks import TaskRepository
from app.schemas.task import TaskCreate, TaskCreateResponse, TaskRead
from app.services.redis_service import RedisService
from app.services.tasks import TaskService

router = APIRouter(prefix="/tasks", tags=["tasks"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=TaskCreateResponse, status_code=201)
async def create_task(
    payload: TaskCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[RedisService, Depends(get_redis_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    x_user_id: Annotated[str | None, Header(alias="X-User-Id")] = None,
) -> TaskCreateResponse:
    rate_limit_user = x_user_id or str(payload.user_id or "anonymous")
    task = await TaskService(db, redis).create_task(payload, idempotency_key, rate_limit_user)
    return TaskCreateResponse(
        task_id=task.id,
        status=task.status,
        message="Task created successfully",
    )


@router.get("", response_model=list[TaskRead])
async def list_tasks(
    db: Annotated[AsyncSession, Depends(get_db)],
    status: TaskStatus | None = Query(default=None),
) -> list[TaskRead]:
    tasks = await TaskRepository(db).list(status=status)
    return [TaskRead.model_validate(task) for task in tasks]


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    task_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[RedisService, Depends(get_redis_service)],
) -> TaskRead:
    task = await TaskService(db, redis).get_task(task_id)
    return TaskRead.model_validate(task)


@router.post("/{task_id}/cancel", response_model=TaskRead)
async def cancel_task(
    task_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[RedisService, Depends(get_redis_service)],
) -> TaskRead:
    task = await TaskService(db, redis).cancel_task(task_id)
    return TaskRead.model_validate(task)


@router.post("/{task_id}/retry", response_model=TaskRead)
async def retry_task(
    task_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[RedisService, Depends(get_redis_service)],
) -> TaskRead:
    task = await TaskService(db, redis).retry_task(task_id)
    return TaskRead.model_validate(task)
