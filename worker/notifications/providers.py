import asyncio
from typing import Any


class NotificationError(RuntimeError):
    pass


async def send_email(payload: dict[str, Any]) -> dict[str, Any]:
    if "to" not in payload or "body" not in payload:
        raise NotificationError("email payload requires to and body")
    await asyncio.sleep(0.05)
    return {"provider": "mock-email", "recipient": payload["to"], "status": "sent"}


async def send_sms(payload: dict[str, Any]) -> dict[str, Any]:
    if "phone" not in payload or "message" not in payload:
        raise NotificationError("sms payload requires phone and message")
    await asyncio.sleep(0.05)
    return {"provider": "mock-sms", "recipient": payload["phone"], "status": "sent"}


async def send_webhook(payload: dict[str, Any]) -> dict[str, Any]:
    if "url" not in payload:
        raise NotificationError("webhook payload requires url")
    if payload.get("force_fail"):
        raise NotificationError("webhook provider forced failure")
    await asyncio.sleep(0.05)
    return {"provider": "mock-webhook", "url": payload["url"], "status": "delivered"}
