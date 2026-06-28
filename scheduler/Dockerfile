FROM python:3.11-slim

WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt
COPY backend /app/backend
COPY scheduler /app/scheduler
ENV PYTHONPATH=/app/backend:/app
CMD ["python", "-m", "scheduler.scheduler"]
