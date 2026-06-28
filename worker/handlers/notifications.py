from typing import Any

from worker.notifications.providers import send_email, send_sms, send_webhook


async def handle_notification(task_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    if task_type.startswith("email."):
        return await send_email(payload)
    if task_type.startswith("sms."):
        return await send_sms(payload)
    if task_type.startswith("webhook."):
        return await send_webhook(payload)
    raise ValueError(f"Unsupported task type: {task_type}")
