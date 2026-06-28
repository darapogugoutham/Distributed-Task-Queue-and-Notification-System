from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_api_key
from app.db.session import get_db
from app.queue.rabbitmq import RabbitMQClient
from app.repositories.tasks import TaskRepository
from app.schemas.task import MetricsResponse

router = APIRouter(tags=["metrics"], dependencies=[Depends(require_api_key)])


@router.get("/metrics", response_model=MetricsResponse)
async def metrics(db: Annotated[AsyncSession, Depends(get_db)]) -> MetricsResponse:
    repo = TaskRepository(db)
    counts = await repo.metrics_counts()
    try:
        queue_depth = RabbitMQClient().queue_depth()
    except Exception:
        queue_depth = -1
    return MetricsResponse(
        **counts,
        avg_processing_time_ms=0,
        active_workers=await repo.active_worker_count(),
        queue_depth=queue_depth,
    )
