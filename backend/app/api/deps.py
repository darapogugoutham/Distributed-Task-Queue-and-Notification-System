from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from app.core.config import get_settings
from app.services.redis_service import RedisService, get_redis


async def require_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
    if x_api_key != get_settings().api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")


async def get_redis_service() -> RedisService:
    redis = get_redis()
    try:
        yield RedisService(redis)
    finally:
        await redis.aclose()
