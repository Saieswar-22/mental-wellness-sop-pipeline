# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 6 — Incident workflow and human review (Complete)  
**Next Phase:** Phase 7 — Frontend

## Working Rules for Any AI Tool

1. Inspect existing files (`git status`, directory listing, file contents) before creating or editing anything.
2. Treat `docs/project-blueprint.md` as the single source of truth. Record any deviation or open decision in `docs/decisions-and-assumptions.md`.
3. Work incrementally one phase at a time; run tests after each phase and update `docs/IMPLEMENTATION_PROGRESS.md` and this file.
4. Keep all dependencies standard (Python, FastAPI, SQLAlchemy, Pydantic, Typer, React, TypeScript, Tailwind CSS, Git). Do **not** introduce MCP, LangChain, or LangGraph.
5. Never commit `.env`, `.venv/`, local databases, real credentials, or real personal/incident data. Use synthetic data only.

## Current Implementation State

- **Phase 0 (`c65ad86`):** Repo layout, blueprint docs, architecture, decision register, RBAC permission matrix, workflow state machines, and Pydantic v2 schemas.
- **Phase 1 (`5160d7d`):** FastAPI foundation, config, redacted JSON logging, JWT/bcrypt auth, PostgreSQL/SQLAlchemy models, Alembic (`0001_phase1_foundation`), `/health`, RBAC routes, `httpx2` TestClient fix (`CD-011`).
- **Phase 2 (`9a235f3`):** `LLMProvider` contract, `DeterministicMockProvider`, `GroqProvider`, provider factory, and `GET /api/settings/provider-status`.
- **Phase 3 (`7c9513e`):** 5 specialized agents, `rubric-v1`, `PipelineOrchestrator`, `WorkflowRun`/`AgentExecution`/`AgentOutput`, Alembic `0002_phase3_agent_pipeline`, `/api/agents`.
- **Phase 4 (`aee9eee`):** Normalized SOP models (`SOP`, `SOPVersion`, `SOPSection`, `SOPReference`, `SOPApproval`), Alembic `0003_phase4_sop_management`, Administrator-only 14-section editor & lifecycle APIs, immutability, and multi-page PyMuPDF PDF export (`CD-012`).
- **Phase 5 (`929560d`):** Section-aware chunking, cached Sentence Transformers (`all-MiniLM-L6-v2`, 384-dim), FAISS `IndexFlatIP`, `IndexStorageBackend`, Alembic `0004_phase5_rag`, Administrator-only `/api/rag` APIs, and `FAISSSOPRetriever` (`CD-013`).
- **Phase 6 (Complete):**
  - `backend/app/db/models/incident.py` + Alembic `0005_phase6_incident_workflow`: `Incident`, `ProposedResponse`, `HumanReview`.
  - `backend/app/services/incident_service.py`: Role/ownership-scoped incident CRUD, submission & workflow execution via `PipelineOrchestrator` + `FAISSSOPRetriever`, `ProposedResponse` snapshot persistence preserving exact SOP versions & chunk references, mandatory human review gate (`finalize`), `close`, and chronological `timeline`.
  - `backend/app/services/review_service.py`: Reviewer queue, proposal inspection, mandatory rationale, self-review block, and Reviewer-only `approve` / `reject` / `request_revision` decisions.
  - `backend/app/api/routes/incidents.py`, `reviews.py`, and updated `reports.py`.
  - Full test suite verified against live PostgreSQL (`mental_wellness_sop` on `localhost:5432`): **94 passed, 0 failed, 0 skipped, 0 warnings**.

## Environment Configuration Notes

- Local PostgreSQL database `mental_wellness_sop` on `localhost:5432` has Alembic migrations `0001 -> 0005` applied and verified.
- Embedding model `sentence-transformers/all-MiniLM-L6-v2` (384 dims) is cached locally; `LLM_PROVIDER=mock` remains default.
- Node `v20.20.2` and npm `10.8.2` are available for Phase 7 frontend setup.

## Exact Next Task (Phase 7 — Frontend)

1. Summarize intended Phase 7 changes, files, and dependencies (Blueprint Section 19.3).
2. Scaffold React + TypeScript + Vite + Tailwind CSS in `frontend/` (Blueprint Section 10).
3. Implement auth context, API client, and role-aware navigation shell (Workspace, Knowledge [Admin-only], Reporting, Administration [Admin-only]) with clear simulated/mock mode banner (`is_simulated`).
4. Implement all required screens:
   - Dashboard (role-scoped operational counts, no misleading clinical scores)
   - Incident Operations Workspace (search/filters, status metrics, sortable/paginated table, 4-step Incident Creation Wizard, 7-tab Incident Detail view)
   - Agent Execution view (timestamps, provider/model, validated outputs, warnings, citations — no hidden reasoning/secrets)
   - Human Review workspace (queue, case & SOP context, approve/reject/request-revision with mandatory rationale)
   - Administrator-only SOP Management (SOP Library, 14-section structured editor, reference manager, lifecycle controls, version history, PDF export, RAG sync/status)
   - Reports and Audit Trail (persisted data, filters, exports) + Admin Users/Settings
5. Add frontend unit/component tests (Vitest + React Testing Library) covering form validation, role-based navigation, incident wizard, human review actions, SOP editor permissions, and loading/error/empty states.
6. Update `docs/IMPLEMENTATION_PROGRESS.md` and this file, run both backend `pytest` and frontend build/tests, and commit.
