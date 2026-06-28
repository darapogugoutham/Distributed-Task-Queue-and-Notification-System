from datetime import datetime

from app.schemas.task import TaskCreate


def test_scheduled_at_naive_datetime_is_normalized_to_utc():
    task = TaskCreate(
        task_type="email.send",
        payload={"to": "user@example.com", "body": "hello"},
        scheduled_at=datetime(2026, 7, 5, 9, 0, 0),
    )

    assert task.scheduled_at.tzinfo is not None
