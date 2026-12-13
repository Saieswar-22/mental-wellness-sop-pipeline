# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 0 — Project setup and specification (Complete)  
**Next Phase:** Phase 1 — Backend foundation

## Working Rules for Any AI Tool

1. Inspect existing files (`git status`, directory listing, file contents) before creating or editing anything.
2. Treat `docs/project-blueprint.md` as the single source of truth. Record any deviation or open decision in `docs/decisions-and-assumptions.md`.
3. Work incrementally one phase at a time; run tests after each phase and update `docs/IMPLEMENTATION_PROGRESS.md` and this file.
4. Keep all dependencies standard (Python, FastAPI, SQLAlchemy, Pydantic, Typer, React, TypeScript, Tailwind CSS, Git). Do **not** introduce MCP, LangChain, or LangGraph.
5. Never commit `.env`, real credentials, or real personal/incident data. Use synthetic data only.

## Current Implementation State

- Git repository initialized on branch `main`.
- Core documentation and directory structure created (`frontend/`, `backend/`, `docs/`, `ai_interaction_log/`, `synthetic_data/`, `scripts/`, `infrastructure/`).
- Open/configurable decisions documented in `docs/decisions-and-assumptions.md` (`OD-001` Jurisdiction, `OD-002` Organization Type, `OD-003` AWS runtime/storage, `OD-004` Auth provider, `OD-005` License).
- Phase 0 schemas, workflow transitions, and RBAC permission matrix implemented under `backend/app/schemas/` and `backend/app/core/permissions.py`.

## Environment Notes

- Python `3.12.5`, Node `v20.20.2`, npm `10.8.2`, Git `2.56.1`, Docker `29.10.1` detected on Windows.
- Python already has `pydantic 2.14.2`, `pydantic-settings 2.10.1`, `faiss-cpu 1.15.1`, `sentence-transformers 6.2.0`, `pymupdf 2.1`, `typer 0.25.1`, `uvicorn 0.35.0`, `passlib 1.7.4`, `python-jose 3.5.0`, `bcrypt 4.3.0`.
- `fastapi`, `sqlalchemy`, `alembic`, `psycopg[binary]` (or `psycopg2-binary`), and `pytest` will need to be installed into a project virtual environment in Phase 1 (verify `python -m venv` / `pip` before Phase 1).

## Exact Next Task (Phase 1 — Backend Foundation)

1. Summarize intended Phase 1 changes, files, and dependencies (per Blueprint Section 19.3).
2. Set up `backend/.venv` (or document/install `fastapi`, `sqlalchemy`, `alembic`, `psycopg`, `pytest`, `httpx`).
3. Implement `backend/app/core/config.py`, `backend/app/core/security.py`, `backend/app/core/logging.py`.
4. Implement SQLAlchemy session & base models (`User`, `Role`, `AuditEvent`, etc.) and Alembic migrations.
5. Implement `/api/auth` (login, current user) and `/health` endpoint with server-side RBAC enforcement.
6. Add Phase 1 tests covering health check, DB migrations, auth, and permitted/forbidden endpoints per role, then commit.
