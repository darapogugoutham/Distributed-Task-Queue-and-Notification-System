import asyncio
import json
import logging
import signal
import uuid
from datetime import datetime, timedelta, timezone

import pika
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.sql import func

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import AsyncSessionLocal
from app.models.task import TaskStatus, WorkerHeartbeat
from app.queue.rabbitmq import DEFAULT_QUEUE, EMAIL_QUEUE, SMS_QUEUE, WEBHOOK_QUEUE, RabbitMQClient, TaskMessage
from app.repositories.tasks import TaskRepository, notification_from_task
from app.services.retry import retry_delay_seconds
from worker.handlers.notifications import handle_notification

configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()
shutdown = False


async def record_heartbeat(queue_name: str) -> None:
    async with AsyncSessionLocal() as db:
        stmt = (
            insert(WorkerHeartbeat)
            .values(
                id=uuid.uuid4(),
                worker_id=settings.worker_id,
                queue_name=queue_name,
                status="active",
            )
            .on_conflict_do_update(
                index_elements=[WorkerHeartbeat.worker_id],
                set_={"queue_name": queue_name, "status": "active", "last_seen_at": func.now()},
            )
        )
        await db.execute(stmt)
        await db.commit()


async def process_message(body: bytes, queue_client: RabbitMQClient) -> None:
    payload = json.loads(body)
    task_id = uuid.UUID(payload["task_id"])
    async with AsyncSessionLocal() as db:
        repo = TaskRepository(db)
        task = await repo.get(task_id)
        if not task or task.status == TaskStatus.CANCELLED:
            return
        await repo.set_status(task, TaskStatus.PROCESSING)
        await db.commit()
        try:
            provider_response = await handle_notification(task.task_type, task.payload)
            notification = notification_from_task(task, "sent", provider_response)
            if notification:
                db.add(notification)
            await repo.record_attempt(task, TaskStatus.COMPLETED)
            await repo.set_status(task, TaskStatus.COMPLETED)
            await db.commit()
            logger.info("task_completed", extra={"nf_task_id": task.id, "nf_task_type": task.task_type})
        except Exception as exc:
            task.retry_count += 1
            await repo.record_attempt(task, TaskStatus.FAILED, str(exc))
            if task.retry_count <= task.max_retries:
                await repo.set_status(task, TaskStatus.RETRYING, str(exc))
                delay = retry_delay_seconds(task.retry_count)
                task.scheduled_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
                await db.commit()
            else:
                await repo.set_status(task, TaskStatus.DEAD_LETTER, str(exc))
                await db.commit()
                queue_client.publish_dead_letter(TaskMessage(task.id, task.task_type))
            logger.exception("task_failed", extra={"nf_task_id": task.id})


def stop(*_: object) -> None:
    global shutdown
    shutdown = True


def main() -> None:
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    client = RabbitMQClient()
    connection = pika.BlockingConnection(pika.URLParameters(settings.rabbitmq_url))
    channel = connection.channel()
    client.setup_topology(channel)
    channel.basic_qos(prefetch_count=1)

    def callback(ch, method, properties, body):
        try:
            asyncio.run(record_heartbeat(method.routing_key))
            asyncio.run(process_message(body, client))
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except Exception:
            logger.exception("worker_message_error")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

    for queue in [DEFAULT_QUEUE, EMAIL_QUEUE, WEBHOOK_QUEUE, SMS_QUEUE]:
        channel.basic_consume(queue=queue, on_message_callback=callback)
    logger.info("worker_started", extra={"nf_worker_id": settings.worker_id})
    while not shutdown:
        connection.process_data_events(time_limit=1)
    connection.close()


if __name__ == "__main__":
    main()
