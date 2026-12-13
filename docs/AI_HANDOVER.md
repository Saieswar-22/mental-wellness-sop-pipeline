# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 2 — Provider abstraction and mock mode (Complete)  
**Next Phase:** Phase 3 — Agent pipeline

## Working Rules for Any AI Tool

1. Inspect existing files (`git status`, directory listing, file contents) before creating or editing anything.
2. Treat `docs/project-blueprint.md` as the single source of truth. Record any deviation or open decision in `docs/decisions-and-assumptions.md`.
3. Work incrementally one phase at a time; run tests after each phase and update `docs/IMPLEMENTATION_PROGRESS.md` and this file.
4. Keep all dependencies standard (Python, FastAPI, SQLAlchemy, Pydantic, Typer, React, TypeScript, Tailwind CSS, Git). Do **not** introduce MCP, LangChain, or LangGraph.
5. Never commit `.env`, `.venv/`, local databases, real credentials, or real personal/incident data. Use synthetic data only.

## Current Implementation State

- **Phase 0 (Complete, committed at `c65ad86`):** Repo layout, blueprint docs, `docs/architecture.md`, `docs/decisions-and-assumptions.md`, `docs/source-register.md`, RBAC permission matrix (`backend/app/core/permissions.py`), workflow state machines (`backend/app/schemas/workflow.py`), and Pydantic v2 schemas (`backend/app/schemas/`).
- **Phase 1 (Complete, committed at `5160d7d`):** FastAPI foundation, config, redacted JSON logging, JWT/bcrypt auth, PostgreSQL/SQLAlchemy models, Alembic (`0001_phase1_foundation`), `/health`, RBAC routes, `httpx2` TestClient fix (`CD-011`). Verified `54 passed, 0 failed` on host PostgreSQL.
- **Phase 2 (Complete):**
  - `backend/app/providers/base.py`: `LLMProvider` ABC, `LLMRequest`, `LLMResponse`, `compute_prompt_hash`, `parse_and_validate_json`, and typed provider exceptions (`ProviderConfigurationError`, `ProviderTimeoutError`, `ProviderRateLimitError`, `ProviderUnavailableError`, `ProviderResponseValidationError`).
  - `backend/app/providers/mock_provider.py`: `DeterministicMockProvider` (offline, zero-credential, deterministic outputs marked `is_simulated=True` and `[SIMULATED MOCK OUTPUT]`).
  - `backend/app/providers/groq_provider.py`: `GroqProvider` using `httpx.Client` against Groq chat completions with `GROQ_API_KEY` & `GROQ_MODEL`, fence stripping, schema validation, and safe error handling.
  - `backend/app/providers/factory.py` + `GET /api/settings/provider-status` (non-secret provider metadata for authenticated users).
  - Phase 2 test suite: `14/14` provider tests passing (`67 passed, 1 skipped` full offline suite with 0 warnings).
  - Per Phase 2 boundary instructions, no agent or orchestrator modules (`backend/app/agents/`, `backend/app/orchestration/`) have been implemented yet.

## Environment Configuration Notes

- Local PostgreSQL runs on `localhost:5432` (when testing live migrations with `TEST_POSTGRES_URL`, ensure target database exists, e.g. via `infrastructure/docker-compose.local.yml` or local PostgreSQL instance).
- `LLM_PROVIDER=mock` remains the default; `GROQ_API_KEY` is optional and unset in tests.

## Exact Next Task (Phase 3 — Agent Pipeline)

1. Summarize intended Phase 3 changes, files, and dependencies (Blueprint Section 19.3).
2. Implement base agent abstraction (`backend/app/agents/base.py`).
3. Implement the five specialized agents:
   - `IntakeAgent` (`backend/app/agents/intake_agent.py`)
   - `TriageAgent` (`backend/app/agents/triage_agent.py`) with documented, versioned non-clinical rubric (`rubric-v1`)
   - `SOPRetrievalAgent` (`backend/app/agents/sop_retrieval_agent.py`) interface (returning explicit no-result state until Phase 5 RAG is wired)
   - `ResponsePlanningAgent` (`backend/app/agents/response_planning_agent.py`)
   - `AuditAgent` (`backend/app/agents/audit_agent.py`)
4. Implement the Python `Orchestrator` (`backend/app/orchestration/orchestrator.py`) controlling execution order, retries/failure handling, provider metadata persistence, and database execution records (`AgentExecution`, `AgentOutput` via Alembic migration `0002`).
5. Add synthetic scenario tests running end-to-end through the orchestrator in mock mode, update docs, run `pytest`, and commit.
