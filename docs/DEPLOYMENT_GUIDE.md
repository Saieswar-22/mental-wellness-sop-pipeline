# Deployment Guide

> **Pre-Deployment Gate:** Do **not** provision paid cloud resources or claim regulatory/compliance certification without stakeholder sign-off, confirmed jurisdiction/organization decisions (`OD-001`–`OD-004`), billing alerts, and explicit deployment approval.

## 1. Deployment-Independent Architecture

The application separates static frontend delivery from the stateful Python FastAPI + RAG + PostgreSQL backend:
- **Frontend (`frontend/`):** Static React + Vite SPA (`dist/`) deployable to AWS Amplify Hosting (see [frontend/amplify.yml](file:///d:/Downloads/Mental%20Wellness/frontend/amplify.yml)) or Vercel. **Amplify Hosting serves static frontend assets only — do not assume Amplify directly hosts the Python FastAPI process.**
- **Backend (`backend/`):** Containerized FastAPI ASGI service ([backend/Dockerfile](file:///d:/Downloads/Mental%20Wellness/backend/Dockerfile)) running as non-root `appuser` with `/health` probe, deployable to AWS (e.g., ECS/Fargate, App Runner, EC2) or fallback platforms (e.g., Render). See [infrastructure/docker-compose.yml](file:///d:/Downloads/Mental%20Wellness/infrastructure/docker-compose.yml) for a self-hosted container topology.
- **Database:** Managed PostgreSQL 16 (AWS RDS PostgreSQL, Aurora, or Neon).

## 2. Production Environment Variables & Validation

In `APP_ENV=staging` or `APP_ENV=production`, `backend/app/core/config.py` automatically validates security constraints on startup:
- `JWT_SECRET_KEY`: **Required** unique secret >= 32 characters (placeholder `CHANGE_ME_LOCAL_DEV_ONLY` is rejected at startup).
- `CORS_ORIGINS`: **Required** JSON list of explicit HTTPS frontend origins (e.g., `["https://app.example.org"]`); wildcard `*` is rejected in staging/production.
- `DATABASE_URL`: Managed PostgreSQL connection URL (`postgresql+psycopg://...?sslmode=require`).
- `LLM_PROVIDER`: `"mock"` (offline demo) or `"groq"` (requires `GROQ_API_KEY` injected from platform Secrets Manager/SSM — never bake keys into images or frontend builds).
- `FAISS_INDEX_PATH` & `LOCAL_STORAGE_PATH`: Mount persistent volume paths (e.g., EFS/EBS/Render Persistent Disk) or extend `IndexStorageBackend` (`backend/app/rag/storage.py`) to S3-compatible object storage.
- Frontend build-time variable: `VITE_API_BASE_URL=https://api.example.org` (contains **zero** secrets; all secrets stay server-side).

## 3. Database Setup & Migrations

1. Provision PostgreSQL 16 with TLS enabled and automated daily snapshots.
2. Execute Alembic migrations from a release task or pre-start step (with least-privilege migration credentials) before switching traffic:
   ```bash
   alembic upgrade head
   alembic check
   ```

## 4. Backend Container & ASGI Startup

Build and verify the container image:
```bash
docker build -t mw-sop-backend:latest ./backend
```
Container startup runs `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers` behind TLS termination (ALB/CloudFront/reverse proxy). Configure reverse-proxy / WAF request body limits and rate limiting (`POST /api/auth/login`, `/api/incidents/*/submit`, `/api/rag/*`).

## 5. Persistent Storage & FAISS Index Rebuilds

- Do **not** rely on ephemeral container disk alone for `faiss_index` shards. Either attach a persistent volume (`FAISS_INDEX_PATH`) or implement S3 synchronization behind `IndexStorageBackend`.
- Because authoritative section text and chunk hashes (`sop_chunks`) live in PostgreSQL, any missing or corrupted FAISS shard is 100% rebuildable via:
  - Web UI (`/sops` -> **Rebuild Index**), or
  - CLI (`mw-sop rag rebuild` -> `mw-sop rag verify`).
- Consider baking or pre-caching `sentence-transformers/all-MiniLM-L6-v2` into the backend runtime volume/image to avoid cold-start HuggingFace downloads in egress-restricted subnets.

## 6. Backups, Recovery, Logging, and Monitoring

- **Backups:** Enable automated PostgreSQL PITR / daily snapshots and periodic exports of `audit_events`, `sop_versions`, `incidents`, `proposed_responses`, and `human_reviews`. Verify restoration cleanly on a staging database quarterly.
- **Logging:** FastAPI outputs single-line structured JSON (`backend/app/core/logging.py`) with `REDACTED_KEYS` automatically masking tokens, passwords, `jwt_secret_key`, `groq_api_key`, `narrative_summary`, and `additional_context`. Ship container stdout to CloudWatch Logs or platform log drains.
- **Monitoring & Billing Guards:** Probe `GET /health` (`application_status` + `database.connected`), alert on HTTP `5xx`, auth `401` spikes, `processing_failed` workflows, and set cloud budgets/billing alarms prior to launching paid resources.
