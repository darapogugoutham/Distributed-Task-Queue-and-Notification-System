# NotifyFlow

A production-style distributed task queue and notification platform for scheduling,
processing, retrying, and monitoring asynchronous jobs.

## Features

- FastAPI REST API for task creation, status lookup, cancellation, manual retry, health, and metrics.
- PostgreSQL durable task ledger with attempts, notifications, worker heartbeats, and indexes.
- RabbitMQ task routing for email, webhook, SMS, default, and dead-letter workloads.
- Redis-backed idempotency keys, rate limiting, scheduler lock, and short-lived status cache.
- Worker service with mock email, webhook, and SMS providers.
- Retry handling with exponential backoff and jitter, driven through `scheduled_at` so delayed retries do not depend on RabbitMQ plugins.
- Scheduler service for future tasks and due retries.
- Docker Compose for backend, worker, scheduler, PostgreSQL, Redis, and RabbitMQ management UI.
- Alembic migration and focused unit tests for retry math, routing, and schema validation.

## Architecture

```text
Client
  |
  v
FastAPI Backend ---- PostgreSQL
  |                     tasks, attempts, notifications, heartbeats
  |
  +---- Redis
  |       idempotency, rate limits, locks, cache
  |
  +---- RabbitMQ exchanges and queues
          task.email.queue
          task.webhook.queue
          task.sms.queue
          task.default.queue
          task.dead_letter.queue
             |
             v
          Worker Service ---- Mock providers

Scheduler scans PostgreSQL for SCHEDULED/RETRYING tasks whose scheduled_at is due,
then republishes them to RabbitMQ.
```

## Local Setup

1. Create a local environment file:

```bash
cp .env.example .env
```

2. Start the stack:

```bash
docker compose up --build
```

3. Apply the database migration:

```bash
docker compose exec backend alembic upgrade head
```

The API runs at `http://localhost:8000`, Swagger docs at `http://localhost:8000/docs`,
the terminal-style operations dashboard at `http://localhost:8000/dashboard`,
and RabbitMQ management at `http://localhost:15672`.

## API Examples

Every protected endpoint expects `X-API-Key: dev-api-key` unless you change `.env`.

Create an immediate email task:

```bash
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key" \
  -H "Idempotency-Key: welcome-001" \
  -d '{
    "task_type": "email.send",
    "payload": {
      "to": "user@example.com",
      "subject": "Welcome",
      "body": "Thanks for signing up!"
    },
    "priority": 5,
    "max_retries": 3
  }'
```

Create a scheduled reminder:

```bash
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key" \
  -d '{
    "task_type": "email.send",
    "payload": {
      "to": "recruiter@example.com",
      "subject": "Follow-up reminder",
      "body": "Follow up about your application."
    },
    "scheduled_at": "2026-07-05T09:00:00Z"
  }'
```

Inspect a task:

```bash
curl -H "X-API-Key: dev-api-key" http://localhost:8000/api/v1/tasks/{task_id}
```

List dead-letter tasks:

```bash
curl -H "X-API-Key: dev-api-key" \
  "http://localhost:8000/api/v1/tasks?status=DEAD_LETTER"
```

## Task Lifecycle

Immediate jobs move from `QUEUED` to `PROCESSING` to `COMPLETED`.
Failed jobs become `RETRYING`, receive a future `scheduled_at`, and are picked up
again by the scheduler. Once retries are exhausted, the worker marks the task
`DEAD_LETTER` and publishes a dead-letter message for inspection.

Scheduled jobs start as `SCHEDULED`, then the scheduler moves them to `QUEUED`.

## Testing

```bash
cd backend
pytest
```

The current tests cover retry backoff, RabbitMQ routing, and Pydantic datetime normalization.

## Resume Talking Points

- Built a distributed task queue and notification backend with FastAPI, PostgreSQL, Redis, RabbitMQ, Docker, and async Python workers.
- Implemented retries with exponential backoff, dead-letter handling, idempotency keys, Redis rate limiting, and durable task status tracking.
- Designed a scheduler service that safely republishes due future jobs and delayed retries using database state plus a Redis lock.
- Added monitoring endpoints, structured JSON logs, worker heartbeat storage, and Dockerized local infrastructure.
