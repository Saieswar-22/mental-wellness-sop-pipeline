# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 5 — RAG (Complete)  
**Next Phase:** Phase 6 — Incident workflow and human review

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
- **Phase 5 (Complete):**
  - `backend/app/db/models/rag.py` + Alembic `0004_phase5_rag`: `SOPIndexJob`, `SOPChunk`, `RetrievedChunk`.
  - `backend/app/rag/`: `storage.py` (`IndexStorageBackend`), `chunking.py` (section-aware chunker + PyMuPDF page extractor), `embeddings.py` (cached `SentenceTransformerEmbeddingProvider` for `all-MiniLM-L6-v2`, 384-dim), `vector_store.py` (`FAISSVectorStore` using `IndexFlatIP` + SHA-256 manifest verification), `ingestion.py` (published-only indexing & error tracking), and `retrieval.py` (`FAISSSOPRetriever` implementing Phase 3 `SOPRetriever`).
  - `backend/app/api/routes/rag.py`: Administrator-only `/api/rag/{status,index,rebuild,jobs,errors,verify}`.
  - `backend/app/api/routes/sops.py` & `agents.py`: Optional `rag_auto_sync_on_publish` hook and `FAISSSOPRetriever` wired into `/api/agents/run-synthetic`.
  - Full test suite verified against live PostgreSQL (`mental_wellness_sop` on `localhost:5432`): **90 passed, 0 failed, 0 skipped, 0 warnings**.

## Environment Configuration Notes

- Local PostgreSQL database `mental_wellness_sop` on `localhost:5432` has Alembic migrations `0001 -> 0004` applied and verified.
- Embedding model `sentence-transformers/all-MiniLM-L6-v2` (384 dims) is cached in local HuggingFace cache (`~/.cache/huggingface`). A fresh machine without the cache will download it on the first RAG indexing/retrieval call unless pre-cached.
- `LLM_PROVIDER=mock` remains the default; `GROQ_API_KEY` is optional and unset in tests.

## Exact Next Task (Phase 6 — Incident Workflow and Human Review)

1. Summarize intended Phase 6 changes, files, and dependencies (Blueprint Section 19.3).
2. Implement `Incident`, `ProposedResponse`, and `HumanReview` ORM models + Alembic migration `0005_phase6_incidents_and_reviews`.
3. Implement Incident intake & workflow service connecting `PipelineOrchestrator` + `FAISSSOPRetriever` + `WorkflowRun` + `ProposedResponse` persistence.
4. Implement `/api/incidents` (create, list/detail scoped by role, update draft/needs_info, submit, run-workflow, finalize after approval, activity timeline) and `/api/reviews` (queue of `awaiting_human_review` cases, Reviewer-only `approve` / `reject` / `request_revision` decisions with mandatory rationale).
5. Enforce mandatory human review gate (AI cannot approve/finalize its own output; `finalized` requires `approved_by_reviewer`), preserve historical SOP version references on incidents, and record full `AuditEvent` trail.
6. Update `test_rbac_endpoints.py` (replacing Phase 1 `501` expectations on `/api/incidents` and `/api/reviews` with live assertions), add comprehensive Phase 6 workflow & gate tests, update docs, run `pytest`, and commit.
