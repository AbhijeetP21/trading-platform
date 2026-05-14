# syntax=docker/dockerfile:1.7

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# build-essential + libpq-dev cover psycopg2 binary fallbacks and any
# wheels without prebuilt linux/arm64 binaries.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Readiness probe used by compose `depends_on: condition: service_healthy`.
# /ready verifies DB + Redis (unlike /health which is a bare liveness
# check), so the frontend isn't released until the backend can actually
# serve real traffic. Long retries cover the first-boot seed step
# (yfinance can take 30s).
HEALTHCHECK --interval=5s --timeout=3s --retries=30 --start-period=10s \
    CMD curl -fsS http://localhost:8000/ready || exit 1

# Container start sequence:
#   1. alembic upgrade head (idempotent — safe on existing DBs)
#   2. seed.py            (idempotent — checks before inserting)
#   3. uvicorn            (the actual long-running process)
# A seed failure (e.g. yfinance unreachable on the build network)
# logs a warning and doesn't block the server starting.
CMD ["bash", "-c", "alembic upgrade head && (python seed.py || echo 'seed skipped — see logs above') && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
