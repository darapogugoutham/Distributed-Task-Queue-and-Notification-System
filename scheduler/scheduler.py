import asyncio
import logging

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import AsyncSessionLocal
from app.models.task import TaskStatus
from app.queue.rabbitmq import RabbitMQClient, TaskMessage
from app.repositories.tasks import TaskRepository
from app.services.redis_service import RedisService, get_redis

configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()


async def enqueue_due_tasks() -> int:
    redis = get_redis()
    redis_service = RedisService(redis)
    try:
        locked = await redis_service.acquire_lock("scheduler_lock", settings.scheduler_interval_seconds)
        if not locked:
            return 0
        async with AsyncSessionLocal() as db:
            repo = TaskRepository(db)
            queue = RabbitMQClient()
            due_tasks = await repo.due_scheduled()
            for task in due_tasks:
                task.scheduled_at = None
                await repo.set_status(task, TaskStatus.QUEUED)
                queue.publish_task(TaskMessage(task.id, task.task_type))
            await db.commit()
            if due_tasks:
                logger.info("scheduled_tasks_enqueued", extra={"nf_count": len(due_tasks)})
            return len(due_tasks)
    finally:
        await redis.aclose()


async def main() -> None:
    while True:
        await enqueue_due_tasks()
        await asyncio.sleep(settings.scheduler_interval_seconds)


if __name__ == "__main__":
    asyncio.run(main())
