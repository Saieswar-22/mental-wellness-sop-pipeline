# AI Handover Notes

**Last Updated:** 2026-12-13  
**Current Phase:** Phase 4 — SOP management (Complete)  
**Next Phase:** Phase 5 — RAG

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
- **Phase 4 (Complete):**
  - `backend/app/db/models/sop.py` + Alembic `0003_phase4_sop_management`: `SOP`, `SOPVersion`, `SOPSection`, `SOPReference`, `SOPApproval`.
  - `backend/app/services/sop_service.py`: 14-section normalization, `Draft -> Review -> Approved -> Published -> Archived` validation, immutable published/non-draft versions, automatic draft branching when editing published SOPs, superseding older published versions on new publication, historical version preservation, and `get_published_sop_passages(db)` helper.
  - `backend/app/services/sop_pdf_service.py`: Multi-page A4 PDF export using `pymupdf.Story` + `DocumentWriter` with running headers, `Page X of Y` footers, metadata, 14 sections, references, and approvals (`CD-012`).
  - `backend/app/api/routes/sops.py`: Administrator-only SOP lifecycle/edit/export endpoints (`/api/sops`, `/api/sop-versions`, `/api/sop-references`) and role-scoped read endpoints.
  - Full test suite verified against live PostgreSQL (`mental_wellness_sop` on `localhost:5432`): **84 passed, 0 failed, 0 skipped, 0 warnings**.

## Environment Configuration Notes

- Local PostgreSQL database `mental_wellness_sop` exists on `localhost:5432` and has Alembic migrations `0001 -> 0002 -> 0003` applied and verified.
- `LLM_PROVIDER=mock` remains the default; `GROQ_API_KEY` is optional and unset in tests.

## Exact Next Task (Phase 5 — RAG)

1. Summarize intended Phase 5 changes, files, and dependencies (Blueprint Section 19.3).
2. Add Sentence Transformers + FAISS dependencies (`backend[rag]`) into `backend/.venv`.
3. Implement `SOPIndexJob` and `RetrievedChunk` ORM models + Alembic migration `0004_phase5_rag`.
4. Implement `backend/app/rag/`:
   - `ingestion.py` (authoritative published SOP record extraction + PyMuPDF text extraction with page numbers; no false OCR claims)
   - `chunking.py` (section-aware chunking preserving SOP code, version, section number/title, page/chunk ID)
   - `embeddings.py` (Sentence Transformers wrapper + deterministic offline fallback/test embedding option if needed)
   - `vector_store.py` (rebuildable FAISS index persisted cleanly + DB chunk metadata)
   - `retrieval.py` (metadata-filtered published-only retrieval implementing Phase 3 `SOPRetriever` protocol!)
5. Wire `/api/rag` routes (`Administrator`-only index/rebuild/status; publishing hooks/triggers RAG indexing cleanly without silently marking failed indexing as ready).
6. Add curated synthetic retrieval evaluation tests, update docs, run `pytest`, and commit.
