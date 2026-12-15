# AI Handover Notes

**Last Updated:** 2026-12-15
**Current Phase:** Production Security Hardening — CLI-Only Production User Bootstrap Implemented & Verified Locally (Uncommitted; Production Supabase Untouched)
**Next Phase:** User review -> commit/deploy -> run manual `mw-sop bootstrap run` procedure against Supabase (`docs/DEPLOYMENT_GUIDE.md` Section 5) & Phase 10.1 hosting review (`docs/deployment/backend-compatibility-report.md`)

## Working Rules for Any AI Tool

1. Inspect existing files (`git status`, directory listing, file contents) before creating or editing anything.
2. Treat `docs/project-blueprint.md` as the single source of truth. Record any deviation or open decision in `docs/decisions-and-assumptions.md`.
3. Work incrementally one phase at a time; run tests after each phase and update `docs/IMPLEMENTATION_PROGRESS.md` and this file.
4. Keep all dependencies standard (Python, FastAPI, SQLAlchemy, Pydantic, Typer, React, TypeScript, Tailwind CSS, Git). Do **not** introduce MCP, LangChain, or LangGraph.
5. Never commit `.env`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `frontend/playwright-report/`, `frontend/test-results/`, `backend/data/`, local databases, real credentials, or real personal/incident data. Use synthetic data only.

## Current Implementation State

- **Phases 0–9 + Cleanup (`1b0d2e0`):** Completed and committed cleanly.
- **Phase 10.1 (Uncommitted Audit Artifacts Pending Review):**
  - Created `docs/deployment/backend-compatibility-report.md` with empirical Linux container image size (`10.1 GB` / `10,087,326,842` bytes, `6.2 GB` `site-packages`), RAM profile (`154.81 MB` startup-only -> `944.22 MB` model load -> `1004.08 MB` peak HWM), mock-mode & persistent volume vs DB rebuild proof, Supabase Session Pooler (`:5432`, IPv4, `sslmode=require`) compatibility analysis, and Render Free / Railway / Vercel comparison.
  - Updated `docs/IMPLEMENTATION_PROGRESS.md` and `docs/AI_HANDOVER.md`.
  - Temporary `mw-sop-backend:audit` Docker image and probe artifacts cleaned up; zero core code modified.
- **WHO Knowledge Base Pre-Loading & Phase 10.4 (Uncommitted Pending Review):**
  - Grounded `SRC-001` against the primary WHO PFA (2011) PDF in `docs/source-register.md` and added idempotent `scripts/seed_knowledge_base.py` pre-loading all 8 published SOPs (`MW-001`–`MW-008`, 112 FAISS chunks).
  - Upgraded `TriageAgent` (`backend/app/agents/triage_agent.py`, `backend/app/agents/rubric.py`) with deterministic+LLM hybrid `ConcernAssessment` (`concern-assessment-v1`, routing tiers `LEVEL 1`–`LEVEL 4`), persisted via `ProposedResponse.concern_assessment_json` (Alembic revision `0006_concern_assessment`), and rendered in `frontend/src/components/incidents/ConcernAssessmentCard.tsx` (`IncidentDetailPage` & `HumanReviewPage`).
  - Added synthetic scenario fixtures `06`–`10` under `synthetic_data/scenarios/` plus `backend/tests/test_concern_assessment.py` and frontend Vitest assertions.
- **System Audit, Assessment & Groq Workflow Alignment (Uncommitted Pending Review):**
  - Completed full 12-area E2E audit in `docs/deployment/system-audit-report.md`, fixed all 5 initial defects, and resolved TEST 1/TEST 2/default-`distress_report` Level 4 findings: distinguished `MANDATORY_INTAKE_FIELDS` vs `optional_missing_fields`, eliminated false Level 4 classifications when optional Step 2 fields are omitted on complete narratives, enforced `LEVEL 1` precedence over missing/contradictory info, and kept `DeterministicMockProvider` strictly grounded in supplied context.
  - Aligned `PipelineOrchestrator` & `GroqProvider` to the 9-step workflow (`Intake -> deterministic pre-rubric + FAISS SOP Retrieval -> Triage/ConcernAssessment (receiving narrative, indicators, and retrieved SOP text) -> ResponsePlanning (receiving narrative, assessment, and retrieved SOP text) -> Audit -> Mandatory Human Review`), with Pydantic validation, escalation non-downgrade guardrails, and unverified SOP citation stripping.
  - Added Administrator runtime **AI Provider Switcher** (`PUT /api/settings/provider`, non-secret `system_settings` key `llm_provider` persistence across restarts, `GROQ_API_KEY` pre-switch validation retaining previous provider on failure, RBAC enforcement, Settings UI switcher + loading/error/success feedback, global `AuthContext`/`AppShell` header update, and per-execution provider/model badges on `IncidentDetailPage` & `AgentExecutionsPage`).
  - Completed **Final System Logic Audit & Defect Remediation** (`docs/deployment/system-audit-report.md` Sections 10–11): eliminated stale `runs[0]`/`proposals[0]` selection and cross-incident/review state leakage, added strict SOP anti-fabrication & human-role coercion across `rubric.py` / `triage_agent.py` / `response_planning_agent.py` / `groq_provider.py`, pruned redundant un-cited Human Reviewer meta-steps (Scenario B), fixed `MW-003` Sec. 8 paraphrase verification (Scenario C), added prominent Reviewer contradiction banners in `HumanReviewPage.tsx` & `IncidentDetailPage.tsx` (Scenario E), propagated `provider`/`model`/`cited_sops`/`evidence_references` into `review.*` and `incident.finalized` audit events, tightened trailing negations & routine `"today"` checks, added verbatim follow-up contradiction preservation in `intake_agent.py`, added assessment-context retrieval cues, and atomic FAISS pointer restoration on indexing failure.
  - Verified post-final-edit with **70 passed** focused backend regression tests (incl. live PostgreSQL), **15 passed** Vitest + `tsc -b && vite build` (`20.33s`), and live `groq/openai/gpt-oss-20b` Scenario B (`4/4` backed, approved/finalized audit trail), Scenario C (`4/4` backed, Level 1 unblocked), and Scenario E (`3/3` backed, contradictions preserved); prior full-suite run recorded **127 passed** backend / **7 passed** Chromium Playwright E2E.
- **CLI-Only Production User Bootstrap & Mandatory First-Login Password Rotation (Uncommitted Pending Review):**
  - Added Alembic revision `0007_must_change_password` (`users.must_change_password` boolean column, default `false`), `POST /api/auth/change-password`, server-side `require_permissions` `403` lock until password rotation, and frontend `/change-password` forced redirect in `ProtectedRoute` + `ChangePasswordPage`.
  - Implemented `mw-sop bootstrap run` (`backend/app/services/bootstrap_service.py` + `backend/app/cli.py`) — CLI-only (zero `/api/auth/bootstrap` HTTP route). Requires `BOOTSTRAP_SECRET` (`>= 32` chars via `hmac.compare_digest`), explicit `--confirm-production-db`, verified `*.supabase.co`/`*.supabase.com` TLS target (refuses local/test hosts & DBs unless `--allow-non-supabase-test-db` in test suites), unique non-demo strong temporary passwords per role (`BOOTSTRAP_*_PASSWORD`), idempotent preservation of existing accounts, and `user.created`/`system.bootstrap_executed`/`auth.password_changed` audit logging with credential redaction in `app/core/logging.py`.
  - Verified locally after final edits: `alembic upgrade head` + `alembic check`, **137 passed, 0 failed, 0 skipped** backend `pytest` (including live PostgreSQL), **16 passed** frontend Vitest, `tsc -b && vite build`, and `npm audit` (`0` vulnerabilities). Production Supabase was NOT contacted or modified.

## Environment Configuration Notes

- Host PostgreSQL runs on `localhost:5432` (`mental_wellness_sop` for pytest/migrations, `mental_wellness_sop_e2e` for Playwright E2E/browser demo).
- Backend `LLM_PROVIDER=mock` remains default and works offline without Groq credentials.

## Pending User Actions & Exact Next Task

1. **Audit Review & Hosting Decision (Phase 10.1 -> 10.2):** Review `docs/deployment/backend-compatibility-report.md` (choose whether to proceed on **Railway Hobby `$5/mo` + persistent volume + Supabase Session Pooler** as lowest-cost unmodified host, or authorize a Phase 10.2 CPU-only PyTorch Dockerfile optimization first) before committing/deploying.
2. **Assignment Disclosure (User Action Required):** Export real AI conversation transcripts and platform shareable URLs into `ai_interaction_log/exports/` per `ai_interaction_log/exports/EXPORT_CHECKLIST.md`.
