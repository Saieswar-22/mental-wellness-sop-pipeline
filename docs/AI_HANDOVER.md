# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 3 — Agent pipeline (Complete)  
**Next Phase:** Phase 4 — SOP management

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
- **Phase 3 (Complete):**
  - `backend/app/schemas/pipeline.py`: Typed input/output/result schemas (`IntakeAgentInput`, `TriageAgentInput`, `SOPRetrievalAgentInput`, `ResponsePlanningAgentInput`, `AuditAgentInput`, `AgentExecutionSummary`, `PipelineRunResult`).
  - `backend/app/agents/rubric.py`: Versioned non-clinical operational rubric (`rubric-v1`, explicit `NON_CLINICAL_RUBRIC_DISCLAIMER`, deterministic `evaluate_operational_rubric`).
  - `backend/app/agents/`: `BaseAgent` (`base.py`), `IntakeAgent` (`intake_agent.py`), `TriageAgent` (`triage_agent.py`), `SOPRetrievalAgent` + `SOPRetriever` protocol (`sop_retrieval_agent.py`), `ResponsePlanningAgent` (`response_planning_agent.py`), `AuditAgent` (`audit_agent.py`).
  - `backend/app/orchestration/orchestrator.py`: `PipelineOrchestrator` coordinating strict stage order, transient retries, human review gate enforcement (`HumanReviewGateError`), and audit logging.
  - `backend/app/db/models/agent_execution.py` + Alembic `0002_phase3_agent_pipeline`: `WorkflowRun`, `AgentExecution`, `AgentOutput`.
  - `backend/app/api/routes/agents.py`: `POST /api/agents/run-synthetic` (`Permission.INCIDENT_RUN_WORKFLOW`) and `GET /api/agents/workflows/{trace_id}` (`Permission.INCIDENT_READ`).
  - Full test suite: **77 passed, 1 skipped, 0 failed, 0 warnings** (`test_postgres_live_migration_and_connectivity` skipped when `TEST_POSTGRES_URL` is unset).

## Environment Configuration Notes

- Local PostgreSQL runs on `localhost:5432`. Run `alembic upgrade head` (and optionally `pytest` with `TEST_POSTGRES_URL` set) on host PostgreSQL to apply migration `0002_phase3_agent_pipeline`.
- `LLM_PROVIDER=mock` remains the default; `GROQ_API_KEY` is optional and unset in tests.

## Exact Next Task (Phase 4 — SOP Management)

1. Summarize intended Phase 4 changes, files, and dependencies (Blueprint Section 19.3).
2. Implement normalized SOP ORM models (`SOP`, `SOPVersion`, `SOPSection`, `SOPReference`, `SOPApproval`) and Alembic migration `0003_phase4_sop_management`.
3. Implement Administrator-only SOP management service and routes (`/api/sops`, `/api/sop-versions`, `/api/sop-references`) supporting the 14-section controlled template, `Draft -> Review -> Approved -> Published -> Archived` lifecycle, immutable published versions, and new-draft cloning when editing a published SOP.
4. Implement PDF export (PyMuPDF / FPDF or clean PDF generator without unsupported claims) and lifecycle audit trail events.
5. Seed synthetic/placeholder SOP templates (`MW-001`..`MW-008` marked draft/authoritative-review-pending as appropriate) and add comprehensive RBAC + immutability + versioning tests.
6. Update `docs/IMPLEMENTATION_PROGRESS.md` and this file, run `pytest`, and commit.
