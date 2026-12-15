# Implementation Progress

**Source of Truth:** [docs/project-blueprint.md](project-blueprint.md)  
**Last Updated:** 2026-12-13

## Phase Overview

| Phase | Name | Status | Notes |
| --- | --- | --- | --- |
| Phase 0 | Project setup and specification | Complete | Repo, blueprint, docs, Pydantic schemas, workflow states, RBAC matrix, 14/14 unit tests passing |
| Phase 1 | Backend foundation | Complete | FastAPI, config, logging, SQLAlchemy models, Alembic (`0001_phase1_foundation`), JWT auth, server-side RBAC, `/health`, 54/54 verified (including live PostgreSQL) |
| Phase 2 | Provider abstraction and mock mode | Complete | `LLMProvider`, `DeterministicMockProvider`, `GroqProvider`, factory DI, `/api/settings/provider-status`, 14/14 provider tests passing |
| Phase 3 | Agent pipeline | Complete | 5 agents, `rubric-v1`, `PipelineOrchestrator`, Alembic `0002_phase3_agent_pipeline`, `/api/agents`, 77 passed / 1 live-PG skipped |
| Phase 4 | SOP management | Complete | Normalized SOP models, Alembic `0003_phase4_sop_management`, Admin-only 14-section APIs, immutable published versions, PyMuPDF PDF export, 84/84 passing (incl. live PostgreSQL) |
| Phase 5 | RAG | Complete | Section-aware chunking, Sentence Transformers (`all-MiniLM-L6-v2`), FAISS `IndexFlatIP`, `IndexStorageBackend`, Alembic `0004_phase5_rag`, `/api/rag` admin APIs, `FAISSSOPRetriever`, 90/90 passing (incl. live PostgreSQL) |
| Phase 6 | Incident workflow and human review | Complete | `Incident`, `ProposedResponse`, `HumanReview`, Alembic `0005_phase6_incident_workflow`, `/api/incidents` & `/api/reviews`, human review gate, activity timeline, 94/94 passing (incl. live PostgreSQL) |
| Phase 7 | Frontend | Complete | React + TypeScript + Vite + Tailwind UI (`frontend/`), RBAC navigation & guards, 4-step Incident Wizard, 7-tab Incident Detail, Agent Execution View, Reviewer-only Human Review Workspace, Admin-only 14-section SOP/RAG UI, Reports/Audit/Users/Settings, 12/12 Vitest tests + TypeScript production build + 94/94 backend tests passing |
| Phase 8 | Full-stack integration & E2E hardening | Complete | Live PostgreSQL + FastAPI (`18000`) + Vite (`15173`) + Chromium Playwright E2E (7/7 passed), accessibility/responsive fixes, Vitest (12/12 passed), `tsc -b && vite build` clean, backend pytest + live PostgreSQL (94/94 passed), `alembic check` clean |
| Phase 9 | Finalization, CLI, documentation & deployment prep | Complete | Typer CLI (`mw-sop` + 5 CLI/security tests), Operator/Admin/Reviewer/Developer/Deployment manuals, `backend/Dockerfile`, `infrastructure/docker-compose.yml`, `frontend/amplify.yml`, production secret/CORS validation, 99/99 backend tests + 12/12 Vitest + 7/7 Playwright E2E passing |
| Phase 10 | Deployment | Pending | Explicit deployment plan approval required prior to provisioning cloud resources |

## Phase 0 Checklist

- [x] Initialize Git repository (`main` branch) and create top-level directory structure
- [x] Save source-of-truth blueprint (`docs/project-blueprint.md`)
- [x] Write `README.md`, `docs/architecture.md`, `docs/decisions-and-assumptions.md`, `docs/source-register.md`
- [x] Create `docs/IMPLEMENTATION_PROGRESS.md` and `docs/AI_HANDOVER.md`
- [x] Define Pydantic schemas (`backend/app/schemas/`), workflow state machines, and RBAC permission matrix (`backend/app/core/permissions.py`)
- [x] Run Phase 0 unit tests and commit to Git

## Phase 1 Checklist

- [x] Create `backend/.venv` and install `backend[api,dev]` dependencies (`fastapi`, `sqlalchemy`, `alembic`, `psycopg[binary]`, `python-jose`, `bcrypt`, `typer`, `pytest`, `httpx`)
- [x] Implement `backend/app/core/config.py`, `backend/app/core/logging.py` (with sensitive-key redaction), and `backend/app/core/security.py`
- [x] Implement SQLAlchemy `Base`, session management, DB health probe, and Phase 1 ORM models (`User`, `AuditEvent`, `SystemSetting`)
- [x] Configure Alembic (`backend/alembic.ini`, `backend/alembic/env.py`) and initial migration `0001_phase1_foundation`
- [x] Add `infrastructure/docker-compose.local.yml` for local PostgreSQL 16
- [x] Implement FastAPI app (`backend/app/main.py`), `/health`, `/api/auth`, `/api/users`, `/api/settings`, `/api/audit`, `/api/reports`, and RBAC-protected `/api/sops`, `/api/incidents`, `/api/reviews`
- [x] Run automated Phase 0 + Phase 1 test suite

## Phase 2 Checklist

- [x] Define shared `LLMProvider` contract, typed `LLMRequest`/`LLMResponse`, and provider exceptions (`backend/app/providers/base.py`)
- [x] Implement offline, zero-credential `DeterministicMockProvider` with `[SIMULATED MOCK OUTPUT]` and `is_simulated=True` labeling (`backend/app/providers/mock_provider.py`)
- [x] Implement optional `GroqProvider` using `GROQ_API_KEY` and `GROQ_MODEL`, with timeout, 429, 401/403, 5xx, and JSON/Pydantic validation error handling (`backend/app/providers/groq_provider.py`)
- [x] Add provider factory (`backend/app/providers/factory.py`) and read-only non-secret `GET /api/settings/provider-status` endpoint
- [x] Add Phase 2 provider contract and error-handling tests (`backend/tests/test_providers.py`)

## Phase 3 Checklist

- [x] Implement typed pipeline I/O schemas (`backend/app/schemas/pipeline.py`) and documented non-clinical rubric `rubric-v1` (`backend/app/agents/rubric.py`)
- [x] Implement `BaseAgent` (`backend/app/agents/base.py`) and the five specialized agents (`intake_agent.py`, `triage_agent.py`, `sop_retrieval_agent.py`, `response_planning_agent.py`, `audit_agent.py`)
- [x] Implement `PipelineOrchestrator` with stage ordering, transient retries, citation checks, and human review gate enforcement (`backend/app/orchestration/orchestrator.py`)
- [x] Implement `WorkflowRun`, `AgentExecution`, and `AgentOutput` ORM models (`backend/app/db/models/agent_execution.py`) and Alembic migration `0002_phase3_agent_pipeline`
- [x] Add RBAC-protected `/api/agents/run-synthetic` and `/api/agents/workflows/{trace_id}` routes (`backend/app/api/routes/agents.py`)
- [x] Run unit and integration tests for all 5 agents, orchestrator, failure/retry, missing-SOP, and DB persistence

## Phase 4 Checklist

- [x] Install `pymupdf>=1.24` in `backend[api]` (`backend/pyproject.toml`) for SOP PDF export (`CD-012`)
- [x] Implement normalized SQLAlchemy models (`SOP`, `SOPVersion`, `SOPSection`, `SOPReference`, `SOPApproval`) in `backend/app/db/models/sop.py` and Alembic migration `0003_phase4_sop_management`
- [x] Implement controlled SOP lifecycle service (`backend/app/services/sop_service.py`) enforcing `Draft -> Review -> Approved -> Published -> Archived`, 14-section template, published immutability, new-draft branching, and `get_published_sop_passages()` integration helper
- [x] Implement multi-page A4 PDF export with headers, page numbers (`Page X of Y`), 14 sections, references, and approval history (`backend/app/services/sop_pdf_service.py`)
- [x] Implement Administrator-only `/api/sops`, `/api/sop-versions`, and `/api/sop-references` endpoints with audit logging (`backend/app/api/routes/sops.py`)
- [x] Run comprehensive SOP lifecycle, immutability, PDF export, RBAC, and live PostgreSQL migration tests

## Phase 5 Checklist

- [x] Install `sentence-transformers>=3.0` (`6.3.0`) and `faiss-cpu>=1.8` (`1.16.1`) into `backend/.venv`
- [x] Implement `SOPIndexJob`, `SOPChunk`, and `RetrievedChunk` ORM models (`backend/app/db/models/rag.py`), Pydantic schemas (`backend/app/schemas/rag.py`), and Alembic migration `0004_phase5_rag`
- [x] Implement `IndexStorageBackend` / `LocalFilesystemIndexStorage` (`backend/app/rag/storage.py`) and section-aware chunker + PyMuPDF page extractor (`backend/app/rag/chunking.py`)
- [x] Implement cached `SentenceTransformerEmbeddingProvider` (`backend/app/rag/embeddings.py`) and `FAISSVectorStore` with SHA-256 manifest verification (`backend/app/rag/vector_store.py`)
- [x] Implement published-only ingestion & failure tracking (`backend/app/rag/ingestion.py`) and `FAISSSOPRetriever` (`backend/app/rag/retrieval.py`) integrated with `SOPRetrievalAgent`
- [x] Implement Administrator-only `/api/rag` endpoints (`status`, `index`, `rebuild`, `jobs`, `errors`, `verify`) and optional publish/archive sync hook
- [x] Run full Phase 5 RAG + live PostgreSQL migration + Phases 0–4 regression suite

## Phase 6 Checklist

- [x] Implement `Incident`, `ProposedResponse`, and `HumanReview` ORM models (`backend/app/db/models/incident.py`), Pydantic schemas (`schemas/incident.py`, `schemas/review.py`), and Alembic migration `0005_phase6_incident_workflow`
- [x] Implement `incident_service.py` connecting `PipelineOrchestrator` + `FAISSSOPRetriever` + `ProposedResponse` snapshots (preserving exact SOP version IDs and chunk citations), resource-level RBAC scoping, mandatory human review gate (`finalize`), `close`, and chronological `timeline`
- [x] Implement `review_service.py` with Reviewer queue, proposal inspection, mandatory rationale validation, self-review block, and Reviewer-only `approve` / `reject` / `request_revision` decisions
- [x] Implement `/api/incidents` and `/api/reviews` routes and expanded `/api/reports/summary` metrics
- [x] Add comprehensive synthetic scenarios and run full test suite including live PostgreSQL migrations

## Test Results

- **Phase 0 (`python -m unittest discover -s backend/tests -t backend -v`):** 14 tests ran, 14 passed, 0 failed.
- **Phase 1 (with `TEST_POSTGRES_URL` configured on host PostgreSQL):** **54 passed, 0 failed**.
- **Phase 2 (`backend/.venv/Scripts/python.exe -m pytest tests/test_providers.py -v`):** 14 passed, 0 failed, 0 warnings.
- **Phase 3 (`backend/.venv/Scripts/python.exe -m pytest tests/test_agents_and_orchestrator.py tests/test_migrations_and_db.py -v`):** 13 passed, 1 skipped (offline mode), 0 failed, 0 warnings.
- **Phase 4 full suite with live PostgreSQL:** **84 passed, 0 failed, 0 skipped, 0 warnings**.
- **Phase 5 full suite with live PostgreSQL:** **90 passed, 0 failed, 0 skipped, 0 warnings**.
- **Phase 6 full suite with live PostgreSQL (`TEST_POSTGRES_URL=postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop`):** **94 passed, 0 failed, 0 skipped, 0 warnings** (includes complete intake->RAG->review->finalize->close, missing info, contradictions, no-SOP match, provider failure & retry, rejection, revision, human review gate enforcement, operator ownership scoping, historical SOP version preservation, and full Phases 0–5 regression).
- **Phase 7 Frontend (`npm test` & `npm run build`) + Backend Regression:** **12/12 frontend Vitest + React Testing Library tests passed** across 3 suites; **`tsc -b && vite build` passed cleanly** (`dist/index.html`, CSS, JS bundle); **94/94 backend tests passed with live PostgreSQL** (`0 failed, 0 skipped, 0 warnings`).
- **Phase 8 Full-Stack Integration & E2E Hardening:**
  - **Playwright Browser E2E (`npm run test:e2e`, Chromium against live FastAPI + Vite + PostgreSQL `mental_wellness_sop_e2e`):** **7 passed, 0 failed** (`31.9s`), covering Auth lifecycle (`401`, `/api/auth/me`, reload persistence, invalid/expired token clear, logout, console secret check), RBAC UI + backend enforcement across all 4 roles (`401`/`403`), `dist/` secret scan, SOP 14-section lifecycle + draft exclusion + RAG indexing/integrity verify + PDF binary export + immutability (`409` on published edit, `v2.0` branch), complete Incident lifecycle (wizard -> draft edit -> submit -> 5 agents + real RAG citations -> Reviewer mandatory rationale + approval -> `403` human review gate checks -> Escape modal + Finalize), `needs_information` clarification recovery + rejection (`403` finalize block) + revision request, Reports, filtered Audit Trail (`sop.published`), Keyboard login, and Desktop/Tablet/Mobile responsive overflow/drawer checks.
  - **Frontend Unit Tests (`cd frontend && npm test`):** **12 passed, 0 failed** across 3 files.
  - **Frontend Production Build (`cd frontend && npm run build`):** `tsc -b && vite build` clean (`dist/index.html`, `23.34 kB` CSS, `449.31 kB` JS bundle).
  - **Backend Suite + Alembic (`pytest -v`, `alembic current`, `alembic check` with live PostgreSQL):** **94 passed, 0 failed, 0 skipped, 0 warnings**; Alembic head `0005_phase6_incident_workflow` with no schema drift.
- **Phase 9 Finalization, CLI & Deployment Readiness:**
  - **Backend + CLI Suite + Live PostgreSQL:** **99 passed, 0 failed, 0 skipped, 0 warnings** (includes `tests/test_cli.py` CLI RBAC/health/db/rag/workflow & staging/production config validator tests).
  - **Frontend Unit Tests + Production Build:** **12 passed, 0 failed**; `tsc -b && vite build` clean.
  - **Playwright Browser E2E:** **7 passed, 0 failed** (`31.5s`) against live PostgreSQL, FastAPI, Vite, and Chromium.
  - **Alembic Verification:** `0005_phase6_incident_workflow (head)`, `alembic check` clean.

## Phase 7 Checklist

- [x] Scaffold React + TypeScript + Vite + Tailwind CSS + React Router + TanStack Query + React Hook Form + Zod (`frontend/`)
- [x] Implement JWT authentication (`sessionStorage`), auto-logout on `401`, explicit `403`/validation/network error banners, and non-clinical / mock simulation badges
- [x] Enforce role-aware navigation & route protection across `administrator`, `incident_operator`, `reviewer`, and `auditor`
- [x] Implement Dashboard, Incident Operations list + 4-step Incident Creation Wizard, and 7-tab Incident Detail view
- [x] Implement Agent Execution View (5 pipeline agents with timestamps, provider metadata, errors, and outputs)
- [x] Implement Reviewer-only Human Review Workspace with mandatory rationale, review history, and confirmation dialog
- [x] Implement Administrator-only SOP Management (14-section structured editor, references, lifecycle transitions, immutability notice + new-draft branching, PDF export, RAG indexing controls)
- [x] Implement Reports, Audit Trail, Users Management, and System Settings / Provider Status views
- [x] Run Vitest suite, TypeScript production build, and live PostgreSQL backend regression suite

## Phase 8 Checklist

- [x] Verify PostgreSQL service, Alembic head (`0005_phase6_incident_workflow`), FastAPI startup/CORS preflight, and Vite dev startup
- [x] Create isolated synthetic PostgreSQL E2E database prep script (`scripts/e2e_prepare.py`) and Playwright runner (`frontend/playwright.config.ts`)
- [x] Harden `IncidentDetailPage.tsx` draft/clarification editor (`reported_at_text`, `location_context`, `immediate_safety_concern_reported`, `support_requested`) so `needs_information` recovery works end-to-end in UI
- [x] Harden `SopManagementPage.tsx` form accessibility (`htmlFor`/`id`/`aria-label`), `AuditTrailPage.tsx` action filter hint, and `ConfirmDialog.tsx` (`Escape` close + `aria-describedby` + `autoFocus` on Cancel)
- [x] Implement and pass 7 Chromium E2E test scenarios (`frontend/e2e/`) verifying workflows A–G, security invariants, responsiveness, and accessibility
- [x] Rerun Vitest (`12/12`), production build (`tsc -b && vite build`), backend pytest + live PostgreSQL (`94/94`), and `alembic check`
- [x] Document Windows PowerShell startup, env vars, and test commands in `README.md`, `docs/IMPLEMENTATION_PROGRESS.md`, and `docs/AI_HANDOVER.md`

## Phase 9 Checklist

- [x] Implement Typer CLI (`backend/app/cli.py`, registered as `mw-sop` in `backend/pyproject.toml`): `version`, `health`, `db status`, `db migrate`, `rag status|index|rebuild|verify`, `workflow run-synthetic`
- [x] Add automated CLI & production config security tests (`backend/tests/test_cli.py`)
- [x] Complete security review and enforce staging/production JWT secret & non-wildcard CORS validation (`backend/app/core/config.py`)
- [x] Prepare deployment-independent manifests (`backend/Dockerfile`, `backend/.dockerignore`, `infrastructure/docker-compose.yml`, `frontend/amplify.yml`) without provisioning paid cloud resources
- [x] Create `docs/OPERATOR_MANUAL.md`, `docs/ADMINISTRATOR_MANUAL.md`, `docs/REVIEWER_MANUAL.md`, `docs/DEVELOPER_MANUAL.md`, and `docs/DEPLOYMENT_GUIDE.md`
- [x] Update `README.md`, `docs/architecture.md`, `docs/IMPLEMENTATION_PROGRESS.md`, and `docs/AI_HANDOVER.md`, and run complete regression verification

## Final Submission Cleanup Checklist

- [x] Add Reviewer Browser-Demo Quickstart (credential-free `LLM_PROVIDER=mock`, `scripts/e2e_prepare.py` demo seeding) to `README.md`
- [x] Create standalone synthetic scenario fixtures (`synthetic_data/scenarios/01..05*.json`) and align `synthetic_data/README.md`
- [x] Distinguish verified vs pending sources in `docs/source-register.md` and add verified ISO 9001:2015 catalog URL (`https://www.iso.org/standard/62085.html`) while keeping `SRC-001` page numbers and jurisdiction laws deferred
- [x] Create `ai_interaction_log/exports/EXPORT_CHECKLIST.md` preserving existing `ai_interaction_log/README.md` rules without fabricating transcripts or share links
- [ ] Export actual AI conversation transcripts and platform shareable links into `ai_interaction_log/exports/` *(Pending manual user action)*

## Phase 10.1 Checklist (Deployment Compatibility Audit — Uncommitted Pending Review)

- [x] Inspect `pyproject.toml`, `Dockerfile`, `docker-compose.yml`, RAG embeddings/FAISS storage, and DB/Alembic config
- [x] Build actual backend Docker image (`10.1 GB` / `10,087,326,842` bytes; `6.2 GB` `site-packages` incl. `3.0 GB` `nvidia`, `1.2 GB` `torch`, `999 MB` `triton`)
- [x] Measure Linux container RAM (`154.81 MB` startup-only -> `944.22 MB` model load -> `1004.08 MB` peak HWM with SentenceTransformer + FAISS)
- [x] Verify container mock mode (`GROQ_API_KEY` unset, 5-agent workflow) and persistent volume vs ephemeral wipe + DB rebuild
- [x] Evaluate Render Free, Railway Free/Trial/Hobby, Vercel Python Functions, and Supabase PostgreSQL compatibility in `docs/deployment/backend-compatibility-report.md`
- [x] Re-run backend regression suite with live PostgreSQL (`99 passed, 0 failed, 0 skipped`)

## WHO Knowledge Base Seeding & Phase 10.4 Checklist

- [x] Verify official WHO *Psychological First Aid: Guide for Field Workers* (2011, ISBN `9789241548205`) primary PDF text and exact chapters/pages (`docs/source-register.md`) and pre-load all 8 published SOPs (`MW-001`–`MW-008`, 112 FAISS chunks) via idempotent `scripts/seed_knowledge_base.py` (`backend/tests/test_seed_knowledge_base.py`)
- [x] Upgrade `TriageAgent`, `rubric.py`, `DeterministicMockProvider`, `AuditAgent`, and `PipelineOrchestrator` with hybrid non-clinical `ConcernAssessment` (`concern-assessment-v1`) and 4 operational routing levels (`LEVEL 1`–`LEVEL 4`) enforcing non-downgrade and anti-fabrication guardrails
- [x] Add `ProposedResponse.concern_assessment_json`, Alembic migration `0006_concern_assessment`, and `incident_service.py` serialization
- [x] Implement `<ConcernAssessmentCard />` in React (`IncidentDetailPage.tsx` Overview & Proposed Response tabs, plus `HumanReviewPage.tsx` Reviewer workspace) distinguishing provisional AI output from human verification
- [x] Add Phase 10.4 synthetic scenarios (`synthetic_data/scenarios/06..10*.json`), `backend/tests/test_concern_assessment.py`, and frontend component test coverage
- [x] Update `docs/project-blueprint.md`, `docs/architecture.md`, `docs/IMPLEMENTATION_PROGRESS.md`, and `docs/AI_HANDOVER.md` and run full backend, frontend, and E2E verification
- [x] Complete full-system E2E audit (`docs/deployment/system-audit-report.md`), remediate all 5 prioritized defects + TEST 1/TEST 2 assessment fixes + UI default-category Level 4 bug; harden `GroqProvider` envelope resilience across all 5 agents and align `PipelineOrchestrator` execution order (`Intake -> deterministic pre-rubric + FAISS SOPRetrieval -> Triage/ConcernAssessment (with actual narrative + indicators + retrieved SOP passages) -> ResponsePlanning (with narrative + indicators + retrieved SOP text) -> Audit -> Human Review`) with regression coverage for both mock and Groq modes (`120` backend pytest incl. live PostgreSQL, `12` Vitest + Vite build, `7` Chromium Playwright E2E)
- [x] Implement Administrator runtime **AI Provider Switcher** (`PUT /api/settings/provider`, non-secret PostgreSQL `system_settings` persistence across restarts, `GROQ_API_KEY` validation against Groq before switching, in-flight workflow provider pinning, Settings UI cards/feedback, and per-execution `ProviderBadge` metadata in `IncidentDetailPage` & `AgentExecutionsPage`)
- [x] Complete **Final System Logic Audit & Defect Remediation** (`docs/deployment/system-audit-report.md` Sections 10–11): fixed stale `runs[0]`/`proposals[0]` UI selection and cross-incident form leakage, enforced strict anti-fabrication & human-role guardrails in `rubric.py` / `response_planning_agent.py` / `groq_provider.py`, eliminated un-cited internal Human Reviewer meta-steps (Scenario B `4/4` backed), fixed `MW-003` Sec. 8 `"superseding software workflow steps"` paraphrase verification while blocking invented SLAs/contacts (Scenario C), added prominent Reviewer contradiction alerts in `HumanReviewPage.tsx` & `IncidentDetailPage.tsx`, retained `provider`/`model`/`cited_sops`/`evidence_references` on `proposal.created`, `review.*`, and `incident.finalized` audit events, tightened trailing negation & routine `"today"` markers, added verbatim follow-up contradiction detection, and protected active FAISS pointer on failed indexing. Verified post-final-edit with **70 passed** focused backend tests (`test_concern_assessment.py`, `test_agents_and_orchestrator.py`, `test_workflows.py`, `test_rbac_endpoints.py`), **15 passed** Vitest + `tsc -b && vite build`, and live `groq/openai/gpt-oss-20b` verification of Scenarios B (`4/4` backed), C (`4/4` backed, Level 1 unblocked), E (`3/3` backed, Level 4 contradictions preserved), and `incident.finalized` audit evidence (prior pre-refinement full run: `127` backend / `7` Chromium E2E).

- [x] Implement **CLI-Only Secure Production User Bootstrap & First-Login Password Rotation** (Alembic revision `0007_must_change_password`, `mw-sop bootstrap run` in `backend/app/services/bootstrap_service.py` + `backend/app/cli.py`, `POST /api/auth/change-password` + `require_permissions` `403` enforcement, frontend `/change-password` route + `ProtectedRoute` redirect, and `docs/DEPLOYMENT_GUIDE.md` Section 5): idempotently creates the four RBAC accounts from unique env-supplied temporary passwords, validates `BOOTSTRAP_SECRET` (`>= 32` chars via `hmac.compare_digest`), validates confirmed Supabase PostgreSQL TLS target while blocking local/test hosts and non-confirmed runs, rejects weak/duplicate/demo passwords, preserves pre-existing accounts untouched, records `user.created` / `system.bootstrap_executed` / `auth.password_changed` audit events, and enforces no HTTP bootstrap route. Verified locally (no production DB touched, uncommitted) with `alembic upgrade head` + `alembic check`, **137 passed, 0 failed, 0 skipped** backend `pytest`, **16 passed** Vitest, `tsc -b && vite build`, and `npm audit` (`0` vulnerabilities).

## Next Steps

1. Review `docs/deployment/backend-compatibility-report.md` and the uncommitted CLI bootstrap changes; decide hosting choice (`Railway Hobby` vs optional CPU-only PyTorch optimization), commit/push cleanly when ready, deploy to Render + Supabase, and execute the one-time `mw-sop bootstrap run` procedure documented in `docs/DEPLOYMENT_GUIDE.md` Section 5.
2. **User Action Required (Assignment Disclosure):** Export genuine AI conversation files and real platform share links into `ai_interaction_log/exports/` per `ai_interaction_log/README.md`.
