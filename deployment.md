# AWS Deployment Plan

## Simple Portfolio Deployment

Use one EC2 instance for the application containers and managed services for state:

- EC2 with Docker Compose for `backend`, `worker`, and `scheduler`.
- RDS PostgreSQL for durable task data.
- ElastiCache Redis for idempotency, rate limits, locks, and cache.
- Amazon MQ RabbitMQ for brokered task delivery.
- CloudWatch Logs for container logs.

Recommended production changes:

- Store secrets in AWS Systems Manager Parameter Store or Secrets Manager.
- Restrict inbound security group rules to the load balancer, SSH bastion, and required service ports.
- Run Alembic migrations as a one-off deployment step.
- Set separate worker replicas for email, webhook, SMS, and default queues as traffic grows.

## Stronger Version

Move the containers to ECS Fargate:

- Application Load Balancer -> ECS service running FastAPI.
- Separate ECS services for workers and scheduler.
- RDS PostgreSQL, ElastiCache Redis, Amazon MQ RabbitMQ.
- CloudWatch dashboards and alarms for queue depth, task failure rate, API latency, and container restarts.

This architecture scales horizontally by increasing backend and worker task counts.
