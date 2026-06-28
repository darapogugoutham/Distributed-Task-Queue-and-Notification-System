import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.task import Task, TaskStatus
from app.queue.rabbitmq import RabbitMQClient, TaskMessage
from app.repositories.tasks import TaskRepository
from app.schemas.task import TaskCreate
from app.services.redis_service import RedisService


class TaskService:
    def __init__(
        self,
        db: AsyncSession,
        redis_service: RedisService,
        queue: RabbitMQClient | None = None,
    ) -> None:
        self.db = db
        self.repo = TaskRepository(db)
        self.redis = redis_service
        self.queue = queue or RabbitMQClient()
        self.settings = get_settings()

    async def create_task(
        self, data: TaskCreate, idempotency_key: str | None, rate_limit_user: str
    ) -> Task:
        allowed = await self.redis.check_rate_limit(
            rate_limit_user, self.settings.rate_limit_tasks_per_minute
        )
        if not allowed:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limited")

        if idempotency_key:
            existing_id = await self.redis.get_idempotent_task(idempotency_key)
            if existing_id:
                task = await self.repo.get(existing_id)
                if task:
                    return task

        task = await self.repo.create(data, idempotency_key)
        if task.status == TaskStatus.QUEUED:
            self.queue.publish_task(TaskMessage(task.id, task.task_type))
        if idempotency_key:
            await self.redis.store_idempotent_task(idempotency_key, task.id)
        await self.redis.cache_task_status(task.id, task.status.value)
        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def get_task(self, task_id: uuid.UUID) -> Task:
        task = await self.repo.get(task_id)
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        return task

    async def cancel_task(self, task_id: uuid.UUID) -> Task:
        task = await self.get_task(task_id)
        if task.status not in {TaskStatus.PENDING, TaskStatus.SCHEDULED, TaskStatus.QUEUED}:
            raise HTTPException(status_code=409, detail=f"Cannot cancel task in {task.status} status")
        await self.repo.set_status(task, TaskStatus.CANCELLED)
        await self.redis.cache_task_status(task.id, task.status.value)
        await self.db.commit()
        return task

    async def retry_task(self, task_id: uuid.UUID) -> Task:
        task = await self.get_task(task_id)
        if task.status not in {TaskStatus.FAILED, TaskStatus.DEAD_LETTER, TaskStatus.RETRYING}:
            raise HTTPException(status_code=409, detail=f"Cannot retry task in {task.status} status")
        task.retry_count = 0
        await self.repo.set_status(task, TaskStatus.QUEUED)
        self.queue.publish_task(TaskMessage(task.id, task.task_type))
        await self.redis.cache_task_status(task.id, task.status.value)
        await self.db.commit()
        return task
