from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_name: str = "NotifyFlow"
    environment: str = "local"
    api_key: str = "dev-api-key"
    database_url: str = "postgresql+asyncpg://taskuser:taskpass@localhost:5432/taskqueue"
    sync_database_url: str = "postgresql://taskuser:taskpass@localhost:5432/taskqueue"
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    rate_limit_tasks_per_minute: int = Field(default=100, ge=1)
    scheduler_interval_seconds: int = Field(default=10, ge=1)
    worker_id: str = "worker-local-1"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
