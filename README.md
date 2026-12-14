# Mental Wellness Crisis Response SOP Pipeline

An AI-assisted procedural support application for authorized organizational staff. It helps staff record incident information, identify missing information and operational flags using a documented non-clinical rubric, retrieve relevant passages from approved and published Standard Operating Procedures (SOPs), generate proposed procedural response plans, and route proposals through mandatory human review.

> **Important Scope Notice:** This application is a workflow and documentation assistant. It is **not** a psychologist, therapist, diagnostic tool, clinical risk-scoring engine, treatment recommendation system, or autonomous emergency decision-maker.

## Key Principles

- **Human accountability first:** Mandatory human reviewer authorization before any proposed response can be finalized.
- **Controlled SOP knowledge:** Only Administrator-approved, published SOP versions are eligible for retrieval; published versions are immutable and historical incidents preserve exact version references.
- **Mock-first & offline-capable:** Includes a deterministic mock LLM provider (`LLM_PROVIDER=mock`) requiring no API keys or internet access, alongside an optional Groq provider configured via environment variables.
- **Non-clinical & transparent:** Uses a versioned non-clinical operational rubric (`rubric-v1`) that makes missing information, uncertainty, and triggering facts explicit.
- **Synthetic data only:** All development, testing, and demonstration scenarios use synthetic records only.

## Repository Structure

```text
mental-wellness-crisis-response/
├── frontend/                   # React + TypeScript + Vite + Tailwind CSS + Playwright E2E
├── backend/                    # Python + FastAPI backend, 5 agents, RAG (FAISS + PyMuPDF)
├── docs/                       # Blueprint, architecture, progress, handover, decisions
├── ai_interaction_log/         # Exported AI development transcripts & index
├── synthetic_data/             # Synthetic test scenarios and seed fixtures
├── scripts/                    # E2E PostgreSQL reset/seed helper (e2e_prepare.py)
└── infrastructure/             # Local PostgreSQL Docker Compose & deployment configs
```

## Documentation Index

- [Project Blueprint (Source of Truth)](docs/project-blueprint.md)
- [Implementation Progress](docs/IMPLEMENTATION_PROGRESS.md)
- [AI Handover Notes](docs/AI_HANDOVER.md)
- [Architecture Overview](docs/architecture.md)
- [Decisions and Assumptions Register](docs/decisions-and-assumptions.md)
- [Authoritative Source Register](docs/source-register.md)
- [Operator Manual](docs/OPERATOR_MANUAL.md)
- [Administrator Manual](docs/ADMINISTRATOR_MANUAL.md)
- [Reviewer Manual](docs/REVIEWER_MANUAL.md)
- [Developer Manual](docs/DEVELOPER_MANUAL.md)
- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)

## Environment Variables

### Backend (`backend/.env` — copy from [backend/.env.example](backend/.env.example))
- `DATABASE_URL`: PostgreSQL SQLAlchemy URL (default `postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop`).
- `JWT_SECRET_KEY`: Random secret for JWT HS256 signing (must be changed outside local dev).
- `CORS_ORIGINS`: Allowed frontend origins JSON list (default `["http://localhost:5173","http://127.0.0.1:5173"]`).
- `LLM_PROVIDER`: `"mock"` (default, offline deterministic simulation) or `"groq"`.
- `GROQ_API_KEY` / `GROQ_MODEL`: Optional Groq credentials when `LLM_PROVIDER=groq`.
- `EMBEDDING_MODEL` / `RAG_EMBEDDING_DIMENSION`: Sentence Transformers model (`sentence-transformers/all-MiniLM-L6-v2`, `384` dims).
- `FAISS_INDEX_PATH` / `LOCAL_STORAGE_PATH`: Local persistent paths for FAISS index shards and storage.
- `JURISDICTION` / `ORGANIZATION_TYPE`: Configurable governance metadata (default `"UNSPECIFIED"`).

### Frontend (`frontend/.env` — copy from [frontend/.env.example](frontend/.env.example))
- `VITE_API_BASE_URL`: Backend API origin (e.g. `http://localhost:8000` or `http://127.0.0.1:8000`; leave empty to use Vite's `/api` dev proxy).

## Local Development Startup (Windows PowerShell)

### 1. Database Startup (PostgreSQL)
Ensure PostgreSQL is running with database `mental_wellness_sop` on `localhost:5432` (or launch Docker Compose on port `5433` via `docker compose -f infrastructure/docker-compose.local.yml up -d` and set `DATABASE_URL` port to `5433`).

Apply Alembic migrations:
```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### 2. Backend Startup (FastAPI)
```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
*Note: If port `8000` or `5173` is already forwarded on your host (for example by Docker/WSL), bind explicit free ports such as `--port 18000` and update `CORS_ORIGINS` and `VITE_API_BASE_URL` accordingly.*

### 3. Frontend Startup (React + Vite)
```powershell
Set-Location frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

## Reviewer Browser-Demo Quickstart (No Groq Key Needed)

Reviewers can run the full web application offline using **`LLM_PROVIDER=mock`** (default) — **no `GROQ_API_KEY` or external LLM API access is required**. RAG embeddings (`sentence-transformers/all-MiniLM-L6-v2`) and FAISS retrieval run locally on CPU.

1. Seed the isolated demo database (`mental_wellness_sop_e2e`) with four strictly synthetic role accounts (never use these seeded demo credentials in production or shared systems; override the demo password anytime via `E2E_SYNTHETIC_PASSWORD`):
   ```powershell
   .\backend\.venv\Scripts\python.exe scripts/e2e_prepare.py
   ```
   Optional — pre-load all 8 authoritative WHO *Psychological First Aid* (2011)-grounded SOPs (`MW-001`–`MW-008`) as published SOP versions and build the local FAISS index so retrieval works immediately without manual SOP uploads:
   ```powershell
   .\backend\.venv\Scripts\python.exe scripts/seed_knowledge_base.py
   ```
2. Start PostgreSQL-backed FastAPI pointing `DATABASE_URL` to `mental_wellness_sop_e2e` and start Vite (`http://127.0.0.1:5173`):
   ```powershell
   # Terminal 1 (Backend in Mock Mode)
   Set-Location backend
   $env:DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop_e2e"
   $env:LLM_PROVIDER="mock"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

   # Terminal 2 (Frontend)
   Set-Location frontend
   npm run dev -- --host 127.0.0.1 --port 5173
   ```
3. Open `http://127.0.0.1:5173/login` and sign in using the synthetic accounts seeded by `scripts/e2e_prepare.py` (default local password configured in `scripts/e2e_prepare.py`, e.g. `SyntheticPass123!` unless overridden via `E2E_SYNTHETIC_PASSWORD`):
   - **Administrator** (`admin-e2e@example.org`): Author `MW-001` 14-section SOP, publish & verify RAG indexing, inspect users/settings.
   - **Incident Operator** (`operator-e2e@example.org`): Submit synthetic scenarios (`synthetic_data/scenarios/`), clarify `needs_information`, finalize approved proposals.
   - **Reviewer** (`reviewer-e2e@example.org`): Review queued proposals in **Human Review** and record mandatory rationale (`Approve` / `Request Revision` / `Reject`).
   - **Auditor** (`auditor-e2e@example.org`): Read-only inspection of Reports, SOP versions, and filtered Audit Trail.

## Verification & Test Commands (Windows PowerShell)

```powershell
# Backend full suite + live PostgreSQL migrations & integrity
Set-Location backend
$env:TEST_POSTGRES_URL="postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop"
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m alembic check

# Frontend Vitest unit/component suite & production build
Set-Location frontend
npm test
npm run build

# Full-stack real-browser E2E suite (resets mental_wellness_sop_e2e DB, runs FastAPI:18000 + Vite:15173 + Chromium)
.\backend\.venv\Scripts\python.exe scripts/e2e_prepare.py
Set-Location frontend
npm run test:e2e
```

## Known Limitations

- E2E suite runs headless Chromium on dedicated local ports (`18000`/`15173`) against `LLM_PROVIDER=mock` and a synthetic PostgreSQL database (`mental_wellness_sop_e2e`).
- Groq live inference is optional and not exercised in CI/offline mode unless `LLM_PROVIDER=groq` and `GROQ_API_KEY` are configured.
- Production cloud deployment (AWS Amplify / backend hosting or Vercel + Render + Neon) and Typer CLI / user manuals remain scheduled for upcoming phases before deployment.

## CLI Quick Usage (`mw-sop`)

```powershell
Set-Location backend
.\.venv\Scripts\mw-sop.exe --help
.\.venv\Scripts\mw-sop.exe version
.\.venv\Scripts\mw-sop.exe health
.\.venv\Scripts\mw-sop.exe db status
```

## Current Status

- **Phases 0–9:** Complete (FastAPI + PostgreSQL + 5 Agents + Controlled SOPs + FAISS RAG + React UI + Playwright E2E + `mw-sop` Typer CLI + Manuals + Docker/Deployment Readiness).
- **Pending Approval:** Production Deployment (see [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) — do not provision paid cloud resources until explicitly approved).
