# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 1 — Backend foundation (Complete)  
**Next Phase:** Phase 2 — Provider abstraction and mock mode

## Working Rules for Any AI Tool

1. Inspect existing files (`git status`, directory listing, file contents) before creating or editing anything.
2. Treat `docs/project-blueprint.md` as the single source of truth. Record any deviation or open decision in `docs/decisions-and-assumptions.md`.
3. Work incrementally one phase at a time; run tests after each phase and update `docs/IMPLEMENTATION_PROGRESS.md` and this file.
4. Keep all dependencies standard (Python, FastAPI, SQLAlchemy, Pydantic, Typer, React, TypeScript, Tailwind CSS, Git). Do **not** introduce MCP, LangChain, or LangGraph.
5. Never commit `.env`, `.venv/`, local databases, real credentials, or real personal/incident data. Use synthetic data only.

## Current Implementation State

- **Phase 0 (Complete, committed at `c65ad86`):** Repo layout, blueprint docs, `docs/architecture.md`, `docs/decisions-and-assumptions.md`, `docs/source-register.md`, RBAC permission matrix (`backend/app/core/permissions.py`), workflow state machines (`backend/app/schemas/workflow.py`), and Pydantic v2 schemas (`backend/app/schemas/`).
- **Phase 1 (Complete):**
  - `backend/.venv` created with `backend[api,dev]` installed (uses direct `bcrypt` instead of `passlib` for Python 3.12 compatibility, `CD-010`; `httpx2>=2.0` added to `dev` to resolve Starlette 1.10 `TestClient` deprecation warning, `CD-011`).
  - Config, redacted JSON logging, and replaceable JWT/bcrypt auth service (`backend/app/core/config.py`, `logging.py`, `security.py`).
  - SQLAlchemy engine/session/health probe and ORM models (`users`, `audit_events`, `system_settings` in `backend/app/db/`).
  - Alembic configured (`backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_phase1_foundation.py`).
  - FastAPI app (`backend/app/main.py`) with `/health`, `/api/auth`, `/api/users`, `/api/settings`, `/api/audit`, `/api/reports`, and RBAC-guarded routes for `/api/sops` (Admin-only writes returning Phase 4 `501`), `/api/incidents` (Admin/Operator writes returning Phase 6 `501`), and `/api/reviews/{id}/decide` (Reviewer-only returning Phase 6 `501`).
  - `infrastructure/docker-compose.local.yml` added for local PostgreSQL 16.
  - Live PostgreSQL verification confirmed by user: **54 passed, 0 failed** (including `test_postgres_live_migration_and_connectivity`).

## Environment Configuration Notes

- Local PostgreSQL runs on `localhost:5432` (when testing live migrations with `TEST_POSTGRES_URL`, ensure target database exists, e.g. via `infrastructure/docker-compose.local.yml` or local PostgreSQL instance).
- `LLM_PROVIDER=mock` remains the default; `GROQ_API_KEY` is optional and unset in tests.

## Exact Next Task (Phase 2 — Provider Abstraction and Mock Mode)

1. Summarize intended Phase 2 changes, files, and dependencies (Blueprint Section 19.3).
2. Define `LLMProvider` base interface (`backend/app/providers/base.py`).
3. Implement `DeterministicMockProvider` (`backend/app/providers/mock_provider.py`) with repeatable, clearly labeled simulated outputs (`is_simulated=True`, zero API keys/internet required).
4. Implement `GroqProvider` (`backend/app/providers/groq_provider.py`) reading `GROQ_API_KEY` and `GROQ_MODEL` from settings with timeout/rate-limit/schema validation handling.
5. Add provider factory/DI selector (`backend/app/providers/factory.py`) and provider unit tests verifying identical contracts and output validation across both modes.
6. Update `docs/IMPLEMENTATION_PROGRESS.md` and this file, run full `pytest`, and commit.
