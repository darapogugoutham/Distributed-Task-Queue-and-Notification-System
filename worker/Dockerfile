FROM python:3.11-slim

WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt
COPY backend /app/backend
COPY worker /app/worker
ENV PYTHONPATH=/app/backend:/app
CMD ["python", "-m", "worker.worker"]
