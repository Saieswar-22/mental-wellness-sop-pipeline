# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 9 — Finalization, CLI, Documentation and Deployment Readiness (Complete)  
**Next Phase:** Phase 10 — Deployment (Await Explicit User Approval)

## Working Rules for Any AI Tool

1. Inspect existing files (`git status`, directory listing, file contents) before creating or editing anything.
2. Treat `docs/project-blueprint.md` as the single source of truth. Record any deviation or open decision in `docs/decisions-and-assumptions.md`.
3. Work incrementally one phase at a time; run tests after each phase and update `docs/IMPLEMENTATION_PROGRESS.md` and this file.
4. Keep all dependencies standard (Python, FastAPI, SQLAlchemy, Pydantic, Typer, React, TypeScript, Tailwind CSS, Git). Do **not** introduce MCP, LangChain, or LangGraph.
5. Never commit `.env`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `frontend/playwright-report/`, `frontend/test-results/`, `backend/data/`, local databases, real credentials, or real personal/incident data. Use synthetic data only.

## Current Implementation State

- **Phases 0–6 (`31c6220`):** FastAPI foundation, mock + optional Groq provider abstraction, 5-agent orchestrator, Alembic `0001 -> 0005`, normalized 14-section SOP management + PDF export, published-only FAISS RAG, and incident workflow + human review gate.
- **Phase 7 (`fcff3f6`):** React + TypeScript + Vite + Tailwind web application (`frontend/`).
- **Phase 8 (`3993b2b`):** Full-stack Playwright Chromium E2E hardening against live PostgreSQL, FastAPI, and Vite (`7/7` E2E tests), plus UI accessibility/recovery fixes.
- **Phase 9 (Complete):**
  - `backend/app/cli.py` + `mw-sop` script entrypoint (`backend/pyproject.toml`): `version`, `health`, `db status`, `db migrate`, `rag status`, `rag index`, `rag rebuild`, `rag verify`, `workflow run-synthetic`, enforcing backend RBAC and mock-mode offline support.
  - `backend/tests/test_cli.py`: automated CLI, RBAC, and production config security tests.
  - Hardened `backend/app/core/config.py` with non-local environment validation rejecting default JWT secret and wildcard CORS in `staging`/`production`.
  - Added `backend/Dockerfile`, `backend/.dockerignore`, `infrastructure/docker-compose.yml`, and `frontend/amplify.yml`.
  - Created `docs/OPERATOR_MANUAL.md`, `docs/ADMINISTRATOR_MANUAL.md`, `docs/REVIEWER_MANUAL.md`, `docs/DEVELOPER_MANUAL.md`, and `docs/DEPLOYMENT_GUIDE.md`; updated `README.md`, `docs/architecture.md`, and `docs/IMPLEMENTATION_PROGRESS.md`.

## Environment Configuration Notes

- Host PostgreSQL runs on `localhost:5432` (`mental_wellness_sop` for pytest/migrations, `mental_wellness_sop_e2e` for Playwright E2E resets).
- Backend `LLM_PROVIDER=mock` remains default and works offline without Groq credentials.

## Exact Next Task (Phase 10 — Deployment, Only After Explicit Approval)

1. Confirm target deployment architecture (`OD-003`), jurisdiction (`OD-001`), organization type (`OD-002`), and cloud cost budgets/alerts before provisioning any cloud resources.
2. Deploy PostgreSQL, FastAPI backend container (`backend/Dockerfile`), persistent FAISS/object storage, and frontend SPA (`frontend/amplify.yml` or fallback hosting) following `docs/DEPLOYMENT_GUIDE.md`.
