# Administrator Manual

> **Governance Boundary:** Administrators govern users, system settings, controlled SOP lifecycles, and published-only RAG indexing. To preserve separation of duties (`CD-006`), **Administrators do not receive Reviewer decision permissions (`review:decide`)** and cannot approve or reject AI incident proposals.

## 1. User and System Administration

### Users (`/users`)
- View all registered users (`GET /api/users`).
- Create new accounts (`POST /api/users`) by assigning `email`, `full_name`, temporary `password` (minimum 8 chars, max 72 UTF-8 bytes), and role (`administrator`, `incident_operator`, `reviewer`, `auditor`).
- Update user role assignments or deactivate/reactivate accounts (`PATCH /api/users/{user_id}`). Deactivated accounts are immediately rejected on future API requests (`401`).

### Provider Status, Runtime Switcher & System Settings (`/settings`)
- View non-secret provider metadata (`GET /api/settings/provider-status`, readable by all signed-in roles) and inspect the top header indicator (`Mock` vs `Groq`). Secrets (`GROQ_API_KEY`, `JWT_SECRET_KEY`) are never displayed or stored in the database.
- Switch active runtime provider (`PUT /api/settings/provider`) between **Mock (Offline Mode)** and **Groq (Real LLM Mode)** without restarting FastAPI (Administrator only). Switching to Groq validates `GROQ_API_KEY` before activating; invalid or missing keys return an explicit error and retain the current provider.
- Monitor `/health` application status and PostgreSQL connectivity.
- Upsert configurable governance settings (`PUT /api/settings/{key}`), including open decisions such as `jurisdiction` and `organization_type`. Secret-like keys are rejected.

## 2. SOP Creation and the 14-Section Structure (`/sops`)

Click **New SOP** to register a controlled document (`POST /api/sops`) with a unique code (`^[A-Z]{2,10}-\d{3}$`, e.g., `MW-001`), title, and `owner_department`. New SOPs initialize as `v1.0` in `Draft` with all 14 standard sections:

1. Document Control
2. Purpose
3. Scope
4. Definitions and Abbreviations
5. Roles and Responsibilities
6. Preconditions and Required Resources
7. Procedure / Workflow
8. Decision Points and Escalation
9. Documentation and Records
10. Exceptions and Special Cases
11. References
12. Related Documents
13. Revision History
14. Approval and Authorization

Edit sections in Draft state and click **Save All 14 Sections** (`PUT /api/sop-versions/{version_id}/sections`).

## 3. Authoritative Reference Management

Within any `Draft` version, attach source metadata (`POST /api/sop-references/{version_id}`): `title`, `publisher`, optional `publication_date`/`url`, and `exact_location` (exact page, section, or clause). Draft references may be deleted (`DELETE /api/sop-references/{ref_id}`); once published, references become immutable.

## 4. Controlled SOP Lifecycle & Version Management

Every SOP version follows a strictly enforced backend state machine:

`Draft -> Review -> Approved -> Published -> Archived`

1. **Submit for Review (`POST /api/sops/{ref}/review`):** Locks Draft edits and enters administrative review.
2. **Approve or Return to Draft (`POST /api/sops/{ref}/approve`):** Moves to `Approved` or returns `Review -> Draft`.
3. **Publish (`POST /api/sops/{ref}/publish`):** Transitions `Approved -> Published`, automatically archives (`superseded`) any previously published version of the same SOP, and runs RAG auto-sync if `RAG_AUTO_SYNC_ON_PUBLISH=true`.
4. **Archive (`POST /api/sops/{ref}/archive`):** Retires a published SOP from future workflow retrieval while keeping `Archived` history intact for past incident traceability.
5. **Version Immutability & Branching:** Published and archived versions cannot be mutated (`409 Conflict`). To update an active SOP, click **Branch New Draft Version** (`POST /api/sops/{ref}/versions`), cloning all sections and references into a new `Draft`.

## 5. PDF Exports

Click **Export PDF** (`GET /api/sops/{ref}/export-pdf?version_id=...`) to download a multi-page A4 PDF rendered by PyMuPDF containing document control metadata, status badges, all 14 sections, references, approval history, and `Page X of Y` footers. Every export emits an `AuditEvent`.

## 6. RAG Indexing and Verification

Only active **Published** SOP versions are ingested into FAISS; `Draft`, `Review`, `Approved`, and `Archived` versions are strictly excluded.

In **RAG Published-Only FAISS Index Administration** on `/sops` (or via `mw-sop rag` CLI):
- **Index Published SOPs (`POST /api/rag/index`)** or **Rebuild Index (`POST /api/rag/rebuild`)**: Generates section-aware chunks in PostgreSQL (`sop_chunks`), embeds with `sentence-transformers/all-MiniLM-L6-v2`, writes `IndexFlatIP`, SHA-256 checksums (`manifest.json`), and `active.json`.
- **Verify Integrity (`GET /api/rag/verify`):** Confirms FAISS vector count matches `manifest.json` and PostgreSQL `sop_chunks` count and validates file SHA-256 hashes.
- **Inspect Jobs & Errors:** Review recent `SOPIndexJob` runs (`GET /api/rag/jobs`) and failed jobs/versions (`GET /api/rag/errors`).

## 7. Provider Configuration & Runtime Persistence

- **Mock Mode (Default):** Default when no provider is persisted in `system_settings` and `LLM_PROVIDER` is unset (`mock`). Operates offline with zero external API keys and marks all outputs `is_simulated=true`.
- **Groq Mode (Optional):** Set `GROQ_API_KEY=<secret>` and optionally `GROQ_MODEL=openai/gpt-oss-20b` in untracked `backend/.env` or server environment, then select **Groq (Real LLM Mode)** on `/settings`. The non-secret choice (`llm_provider` = `'mock'` or `'groq'`) persists across restarts in PostgreSQL `system_settings`, applies only to new workflow executions (never mid-run), and never transmits real sensitive/personal information unless authorized by organizational governance.
