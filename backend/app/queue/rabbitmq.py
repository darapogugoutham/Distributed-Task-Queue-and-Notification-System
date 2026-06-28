import json
import logging
import uuid
from dataclasses import dataclass
from typing import Any

import pika

from app.core.config import get_settings

logger = logging.getLogger(__name__)

TASK_EXCHANGE = "task.exchange"
RETRY_EXCHANGE = "retry.exchange"
DEAD_LETTER_EXCHANGE = "dead_letter.exchange"
DEFAULT_QUEUE = "task.default.queue"
EMAIL_QUEUE = "task.email.queue"
WEBHOOK_QUEUE = "task.webhook.queue"
SMS_QUEUE = "task.sms.queue"
RETRY_QUEUE = "task.retry.queue"
DEAD_LETTER_QUEUE = "task.dead_letter.queue"


@dataclass(frozen=True)
class TaskMessage:
    task_id: uuid.UUID
    task_type: str

    def as_json(self) -> str:
        return json.dumps({"task_id": str(self.task_id), "task_type": self.task_type})


def routing_key_for(task_type: str) -> str:
    if task_type.startswith("email."):
        return "email.send"
    if task_type.startswith("webhook."):
        return "webhook.send"
    if task_type.startswith("sms."):
        return "sms.send"
    return "task.default"


class RabbitMQClient:
    def __init__(self, url: str | None = None) -> None:
        self.url = url or get_settings().rabbitmq_url

    def _connection(self) -> pika.BlockingConnection:
        return pika.BlockingConnection(pika.URLParameters(self.url))

    def setup_topology(self, channel: pika.adapters.blocking_connection.BlockingChannel) -> None:
        channel.exchange_declare(exchange=TASK_EXCHANGE, exchange_type="direct", durable=True)
        channel.exchange_declare(exchange=RETRY_EXCHANGE, exchange_type="direct", durable=True)
        channel.exchange_declare(exchange=DEAD_LETTER_EXCHANGE, exchange_type="direct", durable=True)
        for queue, key in [
            (DEFAULT_QUEUE, "task.default"),
            (EMAIL_QUEUE, "email.send"),
            (WEBHOOK_QUEUE, "webhook.send"),
            (SMS_QUEUE, "sms.send"),
        ]:
            channel.queue_declare(queue=queue, durable=True)
            channel.queue_bind(queue=queue, exchange=TASK_EXCHANGE, routing_key=key)
        channel.queue_declare(queue=RETRY_QUEUE, durable=True)
        channel.queue_bind(queue=RETRY_QUEUE, exchange=RETRY_EXCHANGE, routing_key="task.retry")
        channel.queue_declare(queue=DEAD_LETTER_QUEUE, durable=True)
        channel.queue_bind(
            queue=DEAD_LETTER_QUEUE, exchange=DEAD_LETTER_EXCHANGE, routing_key="task.dead_letter"
        )

    def publish_task(self, message: TaskMessage, delay_seconds: int = 0) -> None:
        exchange = TASK_EXCHANGE if delay_seconds == 0 else RETRY_EXCHANGE
        routing_key = routing_key_for(message.task_type) if delay_seconds == 0 else "task.retry"
        headers: dict[str, Any] = {}
        if delay_seconds:
            headers["x-delay-seconds"] = delay_seconds
        with self._connection() as connection:
            channel = connection.channel()
            self.setup_topology(channel)
            channel.basic_publish(
                exchange=exchange,
                routing_key=routing_key,
                body=message.as_json(),
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json",
                    headers=headers,
                ),
            )
        logger.info(
            "task_published",
            extra={"nf_task_id": message.task_id, "nf_task_type": message.task_type},
        )

    def publish_dead_letter(self, message: TaskMessage) -> None:
        with self._connection() as connection:
            channel = connection.channel()
            self.setup_topology(channel)
            channel.basic_publish(
                exchange=DEAD_LETTER_EXCHANGE,
                routing_key="task.dead_letter",
                body=message.as_json(),
                properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
            )

    def queue_depth(self, queue_name: str = DEFAULT_QUEUE) -> int:
        with self._connection() as connection:
            channel = connection.channel()
            self.setup_topology(channel)
            result = channel.queue_declare(queue=queue_name, durable=True, passive=True)
            return result.method.message_count
