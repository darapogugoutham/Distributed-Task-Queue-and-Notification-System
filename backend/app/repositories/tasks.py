import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Notification, Task, TaskAttempt, TaskStatus, WorkerHeartbeat
from app.schemas.task import TaskCreate


class TaskRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, data: TaskCreate, idempotency_key: str | None) -> Task:
        status = TaskStatus.SCHEDULED if data.scheduled_at else TaskStatus.QUEUED
        task = Task(
            user_id=data.user_id,
            task_type=data.task_type,
            payload=data.payload,
            priority=data.priority,
            max_retries=data.max_retries,
            scheduled_at=data.scheduled_at,
            status=status,
            idempotency_key=idempotency_key,
        )
        self.db.add(task)
        await self.db.flush()
        return task

    async def get(self, task_id: uuid.UUID) -> Task | None:
        return await self.db.get(Task, task_id)

    async def list(self, status: TaskStatus | None = None, limit: int = 100) -> list[Task]:
        stmt = select(Task).order_by(Task.created_at.desc()).limit(limit)
        if status:
            stmt = stmt.where(Task.status == status)
        return list((await self.db.scalars(stmt)).all())

    async def set_status(
        self, task: Task, status: TaskStatus, error_message: str | None = None
    ) -> Task:
        now = datetime.now(timezone.utc)
        task.status = status
        task.error_message = error_message
        if status == TaskStatus.PROCESSING:
            task.started_at = now
        if status == TaskStatus.COMPLETED:
            task.completed_at = now
        if status in {TaskStatus.FAILED, TaskStatus.DEAD_LETTER}:
            task.failed_at = now
        await self.db.flush()
        return task

    async def record_attempt(
        self, task: Task, status: TaskStatus, error_message: str | None = None
    ) -> TaskAttempt:
        attempt = TaskAttempt(
            task_id=task.id,
            attempt_number=task.retry_count + 1,
            status=status,
            error_message=error_message,
            completed_at=datetime.now(timezone.utc),
        )
        self.db.add(attempt)
        await self.db.flush()
        return attempt

    async def due_scheduled(self, limit: int = 100) -> list[Task]:
        stmt = (
            select(Task)
            .where(
                Task.status.in_([TaskStatus.SCHEDULED, TaskStatus.RETRYING]),
                Task.scheduled_at <= func.now(),
            )
            .order_by(Task.scheduled_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list((await self.db.scalars(stmt)).all())

    async def metrics_counts(self) -> dict[str, int]:
        rows = await self.db.execute(select(Task.status, func.count()).group_by(Task.status))
        counts = {status.value: count for status, count in rows.all()}
        return {
            "tasks_created": sum(counts.values()),
            "tasks_completed": counts.get(TaskStatus.COMPLETED.value, 0),
            "tasks_failed": counts.get(TaskStatus.FAILED.value, 0),
            "tasks_dead_letter": counts.get(TaskStatus.DEAD_LETTER.value, 0),
        }

    async def active_worker_count(self) -> int:
        rows = await self.db.scalar(
            select(func.count()).select_from(WorkerHeartbeat).where(WorkerHeartbeat.status == "active")
        )
        return int(rows or 0)


def notification_from_task(task: Task, status: str, provider_response: dict) -> Notification | None:
    if task.task_type.startswith("email."):
        return Notification(
            task_id=task.id,
            channel="email",
            recipient=task.payload.get("to", "unknown"),
            subject=task.payload.get("subject"),
            message=task.payload.get("body"),
            status=status,
            provider_response=provider_response,
        )
    if task.task_type.startswith("sms."):
        return Notification(
            task_id=task.id,
            channel="sms",
            recipient=task.payload.get("phone", "unknown"),
            message=task.payload.get("message"),
            status=status,
            provider_response=provider_response,
        )
    if task.task_type.startswith("webhook."):
        return Notification(
            task_id=task.id,
            channel="webhook",
            recipient=task.payload.get("url", "unknown"),
            status=status,
            provider_response=provider_response,
        )
    return None
