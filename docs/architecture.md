# Architecture Overview

## 1. System Boundary and Purpose

The **Mental Wellness Crisis Response SOP Pipeline** is a workflow, documentation, and procedural support system for authorized organizational staff. It is explicitly non-clinical: it structures incident intake, highlights operational flags and missing information using a transparent rubric, retrieves passages solely from approved and published Standard Operating Procedures (SOPs), drafts a proposed procedural response plan, and enforces mandatory human review before finalization.

## 2. Logical Architecture

```text
+-----------------------------------------------------------------------+
| Frontend (React + TypeScript + Tailwind CSS)                          |
| - Dashboard, Incident Workspace, Agent Execution, Human Review        |
| - Admin-only SOP Editor, Reports & Audit Trail, Admin Settings        |
+-----------------------------------+-----------------------------------+
                                    | HTTPS / JSON REST API
                                    v
+-----------------------------------------------------------------------+
| Backend API Layer (FastAPI + Pydantic)                                |
| - /api/auth, /api/users, /api/incidents, /api/workflows, /api/agents  |
| - /api/reviews, /api/sops, /api/sop-versions, /api/sop-references     |
| - /api/rag, /api/reports, /api/audit, /api/settings                   |
| - Server-side RBAC enforcement (backend/app/core/permissions.py)      |
+-----------------------------------+-----------------------------------+
                                    |
        +---------------------------+---------------------------+
        |                           |                           |
        v                           v                           v
+---------------+         +-------------------+       +-----------------+
| Orchestrator  |         | SOP & RAG Engine  |       | Audit & Reports |
| & 5 Agents    |         | - Structured SOPs |       | - Immutable     |
| - Intake      |-------->| - PyMuPDF extract |       |   AuditEvents   |
| - Triage      |         | - SentenceTransf. |       | - Exportable    |
| - Retrieval   |         | - FAISS index     |       |   Reports       |
| - Planning    |         +-------------------+       +-----------------+
| - Audit       |
+-------+-------+
        |
        v
+-----------------------------------+
| LLM Provider Abstraction          |
| - DeterministicMockProvider       |
| - GroqProvider (env-configured)   |
+-----------------------------------+
        |
        v
+-----------------------------------+
| Persistence & Storage             |
| - PostgreSQL (SQLAlchemy+Alembic) |
| - Object/File Storage Interface   |
+-----------------------------------+
```

## 3. Incident Workflow State Machine

All incident workflow transitions are centrally validated in `backend/app/schemas/workflow.py` (and enforced by the backend service layer). The frontend cannot arbitrarily assign statuses.

### Allowed States

- `draft`: Initial incident record being authored by an Incident Operator.
- `submitted`: Validated incident submitted for AI-assisted procedural processing.
- `processing`: Orchestrator is actively executing the 5-agent pipeline.
- `needs_information`: Intake or Triage detected missing or contradictory fields requiring operator clarification.
- `awaiting_human_review`: Pipeline produced a proposed response plan; awaiting Reviewer decision.
- `revision_requested`: Reviewer requested changes or additional information; returns to operator/processing.
- `approved_by_reviewer`: Reviewer approved the proposed procedural plan with rationale.
- `rejected_by_reviewer`: Reviewer rejected the proposed plan.
- `finalized`: Authorized completion state reachable **only** after `approved_by_reviewer`.
- `closed`: Case archived/closed after finalization or rejection.
- `processing_failed`: Technical/provider failure during orchestration; recoverable via retry back to `processing`.

### Transition Map

| From | Allowed Targets |
| --- | --- |
| `draft` | `submitted` |
| `submitted` | `processing` |
| `processing` | `needs_information`, `awaiting_human_review`, `processing_failed` |
| `needs_information` | `submitted`, `processing` |
| `awaiting_human_review` | `approved_by_reviewer`, `rejected_by_reviewer`, `revision_requested` |
| `revision_requested` | `submitted`, `processing` |
| `approved_by_reviewer` | `finalized` |
| `rejected_by_reviewer` | `closed`, `revision_requested` |
| `finalized` | `closed` |
| `processing_failed` | `processing`, `submitted` |
| `closed` | *(terminal)* |

## 4. SOP Lifecycle State Machine

`draft` -> `review` -> `approved` -> `published` -> `archived`

Key invariants:
- Only **Administrator** users can create, edit, submit for review, approve, publish, archive, or export SOPs (`POST /api/sops`, `PUT /api/sops/{ref}`, `POST /api/sops/{ref}/versions`, `/review`, `/approve`, `/publish`, `/archive`, `/export-pdf`, `/api/sop-versions/{id}/sections`, `/api/sop-references/*`).
- `published` SOP versions are immutable; editing a published SOP branches a new `draft` version cloning prior sections and references.
- Publishing a new version automatically transitions any previously `published` version of the same SOP to `archived` (recorded as `superseded` in `sop_approvals`) so at most one active published version is selected for new workflows.
- `archived` versions remain accessible by version ID (`GET /api/sop-versions/{id}`) for historical incident traceability, and are excluded from `GET /api/sops` and `get_published_sop_passages(db)`.
- Only `published` versions with successful RAG indexing (Phase 5) are eligible for retrieval in new workflows.

## 5. Role & Permission Matrix

Enforced server-side via `backend/app/core/permissions.py`:

| Permission | Administrator | Incident Operator | Reviewer | Auditor |
| --- | :---: | :---: | :---: | :---: |
| `users:manage` | Yes | No | No | No |
| `settings:manage` | Yes | No | No | No |
| `sop:create` / `sop:edit` / `sop:review` / `sop:approve` / `sop:publish` / `sop:archive` | Yes | No | No | No |
| `sop:read_published` | Yes | Yes | Yes | Yes |
| `sop:read_all_versions` | Yes | No | No | Yes |
| `sop:export_pdf` | Yes | No | No | No |
| `rag:manage` | Yes | No | No | No |
| `incident:create` / `incident:update_own` / `incident:submit` / `incident:run_workflow` | Yes | Yes | No | No |
| `incident:read` | Yes | Yes (scoped) | Yes | Yes |
| `review:decide` (`approve` / `reject` / `request_revision`) | No* | No | Yes | No |
| `incident:finalize` | Yes | Yes | Yes | No |
| `reports:read` / `reports:export` | Yes | No | Yes | Yes |
| `audit:read` | Yes | No | No | Yes |

*\*Note: Keeping SOP approval/publishing (`Administrator`) separate from incident response review (`Reviewer`) enforces separation of duties per blueprint Section 4.2. See `docs/decisions-and-assumptions.md`.*

## 6. RAG Pipeline Architecture & Configuration

- **Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, configurable via `EMBEDDING_MODEL` and `RAG_EMBEDDING_DIMENSION`). Loaded once per process via a thread-safe singleton cache (`local_files_only=True` first, falling back to download on first local run when uncached).
- **Chunking Strategy:** Section-aware splitting (`backend/app/rag/chunking.py`) bounded by `RAG_CHUNK_SIZE_CHARS=800` and `RAG_CHUNK_OVERLAP_CHARS=120`, never crossing section boundaries. Preserves `sop_id`, `sop_code`, `sop_title`, `sop_version_id`, `version_number`, `section_number`, `section_title`, `page_number` (when available), `source_location`, `chunk_id`, `published_at`, and `content_sha256`.
- **Vector Index & Similarity Metric:** `faiss.IndexFlatIP` over L2-normalized `float32` vectors (`cosine_ip`), filtered by `RAG_SIMILARITY_THRESHOLD=0.30` and `RAG_TOP_K=5`.
- **Storage & Rebuildability:** FAISS binary (`index.faiss`), SHA-256 checksum manifest (`manifest.json`), and `active.json` pointer persist through `IndexStorageBackend` (`LocalFilesystemIndexStorage` under `FAISS_INDEX_PATH`, replaceable with cloud object storage in Phase 10). Authoritative chunk text and metadata persist in `sop_chunks` (PostgreSQL) so indexes are 100% rebuildable.
- **Published-Only Enforcement:** Ingestion (`ingest_published_sops`) and retrieval (`FAISSSOPRetriever`) filter strictly on `SOPVersion.status == "published"` and `SOP.is_archived == False`. Historical retrieval citations persist in `retrieved_chunks`.

## 7. CLI & Deployment-Independent Architecture

- **Typer CLI (`mw-sop`):** Implemented in `backend/app/cli.py` and registered via `[project.scripts]` (`backend/pyproject.toml`). Exposes `version`, `health`, `db status`, `db migrate`, `rag status|index|rebuild|verify`, and `workflow run-synthetic`, sharing backend services, RBAC permission checks, and redacted JSON/safe output.
- **Container & Static Build Separation:** `backend/Dockerfile` builds a non-root Python 3.12 FastAPI + RAG + CLI container with `/health` check and persistent `/app/data/*` mounts; `frontend/amplify.yml` and `VITE_API_BASE_URL` target decoupled static SPA hosting; `backend/app/core/config.py` blocks placeholder JWT secrets and wildcard CORS when `APP_ENV` is `staging` or `production`.

## 8. Non-Clinical Concern Assessment & Operational Routing (Phase 10.4)

- **Upgraded Triage Stage (`TriageAgent` + `concern-assessment-v1`):** Produces a validated `ConcernAssessment` object alongside `rubric-v1` flags (`concern_category`, `operational_indicators`, `urgency_level`, `urgency_label`, `information_gaps`, `contradictions`, `recommended_routing_action`, `recommendation_rationale`, `sop_citations`, `uncertainty_explanation`, `requires_human_review=True`, `escalation_required`, `assessment_version`).
- **Four Operational Routing Levels vs Clinical Assessment:**
  - *Operational routing* classifies administrative urgency and human coordination timing (`LEVEL 1 — IMMEDIATE HUMAN ATTENTION`, `LEVEL 2 — PROMPT HUMAN FOLLOW-UP`, `LEVEL 3 — ROUTINE SUPPORT COORDINATION`, `LEVEL 4 — INSUFFICIENT INFORMATION`) strictly from supplied input facts.
  - It explicitly **excludes** psychiatric diagnosis, validated clinical risk scoring, treatment advice, or claims that an individual is safe or needs no human support (Level 3 still mandates active routine human support coordination and Reviewer verification).
- **Hybrid Enforcement Guardrails (`backend/app/agents/rubric.py`):** Deterministic rules evaluate mandatory escalation and missing/contradictory triggers first; optional LLM output (Mock or Groq) supplies contextual rationale while deterministic validation blocks any attempt to downgrade an explicit escalation requirement, promote incomplete/contradictory cases out of Level 4, fabricate evidence, or emit prohibited safety/diagnostic claims.
- **Persistence & UI Oversight:** `PipelineOrchestrator` enriches `ConcernAssessment.sop_citations` strictly from published `SOPRetrievalAgent` passages (or documents an explicit limitation when no relevant SOP matches). `ProposedResponse.concern_assessment_json` (Alembic revision `0006_concern_assessment`) persists the structured assessment for rendering in `ConcernAssessmentCard` across both `IncidentDetailPage` and `HumanReviewPage`, preserving visual separation between provisional AI recommendations and human Reviewer decisions.
