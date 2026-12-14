# Production multi-stage Dockerfile for FastAPI backend + RAG + mw-sop CLI
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_ENV=production \
    PORT=8000 \
    LOCAL_STORAGE_PATH=/app/data/storage \
    FAISS_INDEX_PATH=/app/data/faiss_index

WORKDIR /app

# Create non-root runtime user and persistent mount directory
RUN groupadd --system appuser && useradd --system --gid appuser appuser \
    && mkdir -p /app/data/storage /app/data/faiss_index

COPY pyproject.toml alembic.ini ./
COPY alembic ./alembic
COPY app ./app

RUN pip install --upgrade pip \
    && pip install --no-cache-dir ".[api,rag]" \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/health', timeout=3)"

# Run Alembic migrations before starting FastAPI; fail fast if migrations fail
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
