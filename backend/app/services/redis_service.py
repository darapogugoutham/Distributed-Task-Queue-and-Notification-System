import uuid

from redis.asyncio import Redis

from app.core.config import get_settings


def get_redis() -> Redis:
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


class RedisService:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def get_idempotent_task(self, key: str) -> uuid.UUID | None:
        value = await self.redis.get(f"idempotency:{key}")
        return uuid.UUID(value) if value else None

    async def store_idempotent_task(self, key: str, task_id: uuid.UUID) -> None:
        await self.redis.set(f"idempotency:{key}", str(task_id), ex=24 * 60 * 60)

    async def check_rate_limit(self, user_id: str, limit: int) -> bool:
        key = f"rate_limit:user:{user_id}"
        count = await self.redis.incr(key)
        if count == 1:
            await self.redis.expire(key, 60)
        return count <= limit

    async def cache_task_status(self, task_id: uuid.UUID, status: str) -> None:
        await self.redis.set(f"task_status:{task_id}", status, ex=300)

    async def acquire_lock(self, key: str, ttl_seconds: int) -> bool:
        return bool(await self.redis.set(key, "1", nx=True, ex=ttl_seconds))

    async def heartbeat(self, worker_id: str, queue_name: str) -> None:
        await self.redis.set(f"worker_heartbeat:{worker_id}", queue_name, ex=60)
