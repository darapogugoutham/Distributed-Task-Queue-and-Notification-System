# NotifyFlow Architecture

NotifyFlow separates API ingestion, durable state, queue delivery, background work,
and scheduling into explicit services.

## Components

- `backend`: FastAPI application that validates requests, enforces API key authentication,
  applies Redis rate limits, stores tasks in PostgreSQL, and publishes immediate tasks.
- `worker`: RabbitMQ consumer that marks tasks processing, invokes notification handlers,
  records attempts, and either completes, reschedules, or dead-letters jobs.
- `scheduler`: Periodic process that acquires a Redis lock, scans PostgreSQL for due
  `SCHEDULED` or `RETRYING` tasks, and republishes them to RabbitMQ.
- `postgres`: Durable source of truth for tasks, attempts, notifications, users, and worker heartbeats.
- `redis`: Temporary operational state for idempotency, rate limiting, locks, and cache entries.
- `rabbitmq`: Message broker for asynchronous task delivery and dead-letter visibility.

## Queue Design

The `task.exchange` direct exchange routes these task types:

- `email.send` -> `task.email.queue`
- `webhook.send` -> `task.webhook.queue`
- `sms.send` -> `task.sms.queue`
- other workloads -> `task.default.queue`

The `dead_letter.exchange` routes permanent failures to `task.dead_letter.queue`.

Retries are intentionally scheduled through PostgreSQL instead of relying on a
RabbitMQ delayed-message plugin. That keeps the local stack portable and makes
retry state auditable through the `tasks` table.

## Reliability Decisions

- RabbitMQ messages are acknowledged only after worker processing finishes.
- Task attempts are recorded for every success or failure.
- Failed jobs use exponential backoff plus jitter.
- The scheduler uses a Redis lock and PostgreSQL row locking to avoid duplicate enqueue work.
- Idempotency keys are cached in Redis for 24 hours to prevent duplicate submissions.
- Rate limits use Redis counters with 60-second expiry windows.
