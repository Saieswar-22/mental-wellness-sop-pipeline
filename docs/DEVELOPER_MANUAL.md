# Developer Manual

## 1. Architecture & Non-Goals

- **Architecture:** Decoupled React/TypeScript SPA (`frontend/`) consuming a stateless FastAPI REST API (`backend/`) backed by PostgreSQL (SQLAlchemy 2 + Alembic), custom 5-agent orchestrator, local Sentence Transformers + FAISS RAG, and Typer CLI (`mw-sop`).
- **Explicit Exclusions:** No MCP servers, LangChain, or LangGraph are used; all agent orchestration, schema validation, and RAG retrieval live in transparent Python modules.
- See [Architecture Overview](architecture.md) and [Decisions and Assumptions Register](decisions-and-assumptions.md) (`CD-001`–`CD-013`, `OD-001`–`OD-005`).

## 2. Repository Layout

- `backend/app/core/`: `config.py` (Pydantic `Settings` + production security validator), `permissions.py` (RBAC matrix), `security.py` (bcrypt + HS256 JWT adapter), `logging.py` (redacted structured JSON logger).
- `backend/app/db/`: `base.py`, `session.py`, and ORM models (`user.py`, `audit.py`, `setting.py`, `agent_execution.py`, `sop.py`, `rag.py`, `incident.py`).
- `backend/app/schemas/`: Pydantic v2 request/response and workflow state transition schemas.
- `backend/app/providers/`: `base.py` (`LLMProvider`), `mock_provider.py` (`DeterministicMockProvider`), `groq_provider.py` (`GroqProvider`), `factory.py`.
- `backend/app/agents/` & `backend/app/orchestration/`: `rubric.py` (`rubric-v1`), `base.py`, 5 specialized agents (`intake`, `triage`, `sop_retrieval`, `response_planning`, `audit`), `orchestrator.py` (`PipelineOrchestrator`).
- `backend/app/rag/`: `chunking.py`, `embeddings.py`, `storage.py` (`IndexStorageBackend`), `vector_store.py` (`FAISSVectorStore`), `ingestion.py`, `retrieval.py` (`FAISSSOPRetriever`).
- `backend/app/services/` & `backend/app/api/routes/`: Service layer and FastAPI routers.
- `backend/app/cli.py`: Typer CLI (`mw-sop`) reusing backend services and RBAC.
- `frontend/src/`: `api/`, `auth/`, `components/`, `pages/`, `types/`, `utils/`, `validation/`, `test/`.
- `frontend/e2e/`: Playwright end-to-end specifications (`playwright.config.ts`).

## 3. Database Models & Migrations

Alembic migrations live in `backend/alembic/versions/`:
1. `0001_phase1_foundation`: `users`, `audit_events`, `system_settings`
2. `0002_phase3_agent_pipeline`: `workflow_runs`, `agent_executions`, `agent_outputs`
3. `0003_phase4_sop_management`: `sops`, `sop_versions`, `sop_sections`, `sop_references`, `sop_approvals`
4. `0004_phase5_rag`: `sop_index_jobs`, `sop_chunks`, `retrieved_chunks`
5. `0005_phase6_incident_workflow`: `incidents`, `proposed_responses`, `human_reviews`

Run migrations: `.\.venv\Scripts\python.exe -m alembic upgrade head`. Verify parity: `.\.venv\Scripts\python.exe -m alembic check`.

## 4. API Routes Summary

- Health & Auth: `/health`, `/api/auth/login`, `/api/auth/me`
- Users & Settings: `/api/users` (`GET`, `POST`, `PATCH`), `/api/settings/provider-status`, `/api/settings` (`GET`, `PUT`)
- SOPs & RAG: `/api/sops` (`GET`, `all-versions`, `{ref}/versions`, `{ref}`, `POST`, `PUT`, `/versions`, `/review`, `/approve`, `/publish`, `/archive`, `/export-pdf`), `/api/sop-versions/{id}/sections`, `/api/sop-references/*`, `/api/rag` (`status`, `index`, `rebuild`, `jobs`, `errors`, `verify`)
- Incidents, Agents & Reviews: `/api/incidents` (`GET`, `POST`, `{ref}`, `PUT`, `submit`, `run-workflow`, `workflows`, `timeline`, `finalize`, `close`), `/api/agents` (`run-synthetic`, `workflows/{trace_id}`), `/api/reviews` (`queue`, `{ref}`, `history`, `decide`)
- Reports & Audit: `/api/reports/summary`, `/api/audit`

Interactive OpenAPI docs run at `http://127.0.0.1:8000/api/docs` when backend is started locally.

## 5. LLM Provider Abstraction, Runtime Switcher & Mock Mode

`PipelineOrchestrator` consumes an `LLMProvider` instance resolved at workflow start via `get_llm_provider(settings, db=db)`:
- `resolve_active_provider_mode(db, settings)` checks non-secret `SystemSetting(key="llm_provider")` (`'mock'` or `'groq'`) before falling back to `settings.llm_provider` (`'mock'` default). Switching via `PUT /api/settings/provider` (Administrator only) validates `GROQ_API_KEY` against Groq before persisting `'groq'`, rejects secret keys on `PUT /api/settings/{key}`, persists across restarts, and leaves in-flight workflows pinned to their starting provider.
- `DeterministicMockProvider` (`mock`): Offline, zero-credential deterministic JSON generator validated against Pydantic agent output models and labeled `is_simulated=True`.
- `GroqProvider` (`groq`): Calls Groq's OpenAI-compatible chat completions endpoint with strict timeouts, status error handling (`401`, `403`, `429`, `5xx`), JSON extraction, envelope metadata normalization, and Pydantic validation.

## 6. RAG Implementation

- Section-aware chunking (`RAG_CHUNK_SIZE_CHARS=800`, `RAG_CHUNK_OVERLAP_CHARS=120`) strictly filters `SOPVersion.status == "published"` and `SOP.is_archived == False`.
- Process-cached `SentenceTransformerEmbeddingProvider` (`sentence-transformers/all-MiniLM-L6-v2`, 384 dims) normalizes float32 embeddings into `faiss.IndexFlatIP` (`cosine_ip`, default `RAG_SIMILARITY_THRESHOLD=0.30`, `RAG_TOP_K=5`).
- Artifacts persist behind `IndexStorageBackend` (`index.faiss`, `manifest.json`, `active.json`) alongside PostgreSQL `sop_chunks`, making FAISS fully rebuildable.

## 7. Local Development, CLI & Testing (Windows PowerShell)

```powershell
# Backend virtual env (editable install provides mw-sop CLI)
Set-Location backend
.\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
.\.venv\Scripts\mw-sop.exe --help
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Backend pytest + live PostgreSQL
$env:TEST_POSTGRES_URL="postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop"
.\.venv\Scripts\python.exe -m pytest -v

# Frontend dev, unit tests, production build, and Playwright E2E
Set-Location frontend
npm install
npm test
npm run build
..\backend\.venv\Scripts\python.exe ..\scripts\e2e_prepare.py
npm run test:e2e
```

## 8. Troubleshooting

- **Ports `8000`/`5173` already occupied on Windows (`com.docker.backend` / `wslrelay`):** Start Uvicorn and Vite on free loopback ports (e.g., `18000` and `15173`) and align `CORS_ORIGINS` and `VITE_API_BASE_URL`.
- **First local Sentence Transformers run offline:** Pre-cache `sentence-transformers/all-MiniLM-L6-v2` on a network-enabled step; runtime subsequently loads with `local_files_only=True`.
- **Email validation in Pydantic:** Synthetic test emails must use valid non-reserved TLDs (such as `@example.org` rather than `.local`).
