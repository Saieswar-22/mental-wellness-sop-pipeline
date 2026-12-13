# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 9 (`60a371b`) + Final Submission Cleanup (Complete; **AI Interaction Exports Pending User Action**)  
**Next Phase:** Phase 10 — Deployment (Await Explicit User Approval)

## Working Rules for Any AI Tool

1. Inspect existing files (`git status`, directory listing, file contents) before creating or editing anything.
2. Treat `docs/project-blueprint.md` as the single source of truth. Record any deviation or open decision in `docs/decisions-and-assumptions.md`.
3. Work incrementally one phase at a time; run tests after each phase and update `docs/IMPLEMENTATION_PROGRESS.md` and this file.
4. Keep all dependencies standard (Python, FastAPI, SQLAlchemy, Pydantic, Typer, React, TypeScript, Tailwind CSS, Git). Do **not** introduce MCP, LangChain, or LangGraph.
5. Never commit `.env`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `frontend/playwright-report/`, `frontend/test-results/`, `backend/data/`, local databases, real credentials, or real personal/incident data. Use synthetic data only.

## Current Implementation State

- **Phases 0–9 (`60a371b`):** Completed and verified (FastAPI + PostgreSQL + 5-agent orchestrator + mock/optional Groq providers + controlled 14-section SOP lifecycle + PDF export + FAISS RAG + React UI + Playwright E2E + `mw-sop` Typer CLI + 5 manuals + `backend/Dockerfile`, `infrastructure/docker-compose.yml`, `frontend/amplify.yml`).
- **Final Submission Cleanup:**
  - Added Reviewer Browser-Demo Quickstart to `README.md` documenting offline `LLM_PROVIDER=mock` usage without Groq credentials and local-only `scripts/e2e_prepare.py` demo seeding.
  - Added standalone fictional JSON fixtures under `synthetic_data/scenarios/` (`01_complete_intake_and_sop.json` through `05_review_rejection_and_revision.json`) and updated `synthetic_data/README.md`.
  - Updated `docs/source-register.md` to separate verified `SRC-002` catalog URL (`https://www.iso.org/standard/62085.html`) from pending `SRC-001` page verification and deferred jurisdiction laws (`OD-001`).
  - Created `ai_interaction_log/exports/EXPORT_CHECKLIST.md` and updated `ai_interaction_log/README.md` without fabricating transcripts or share links. Actual AI exports remain **Pending User Action**.

## Environment Configuration Notes

- Host PostgreSQL runs on `localhost:5432` (`mental_wellness_sop` for pytest/migrations, `mental_wellness_sop_e2e` for Playwright E2E resets).
- Backend `LLM_PROVIDER=mock` remains default and works offline without Groq credentials.

## Pending User Actions & Exact Next Task

1. **Assignment Disclosure (User Action Required):** Export real AI conversation transcripts and platform shareable URLs (where available) into `ai_interaction_log/exports/` following `ai_interaction_log/exports/EXPORT_CHECKLIST.md`, and update `ai_interaction_log/README.md`.
2. **Pre-Deployment Gate (`OD-001`–`OD-005`):** Confirm jurisdiction, organization type, target deployment hosting, and billing alerts prior to executing Phase 10 (`docs/DEPLOYMENT_GUIDE.md`).
