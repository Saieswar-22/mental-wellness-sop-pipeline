# Operator Manual

> **System Boundary Notice:** The Mental Wellness Crisis Response SOP Pipeline is an **AI-assisted procedural support application**. It does **not** perform clinical diagnosis, psychological assessment, risk scoring, therapy, or autonomous emergency dispatch. Always follow approved organizational policy and escalate urgent real-world emergencies through official channels. Use **synthetic data only** in development and demonstration environments.

## 1. Login and Role Access

1. Navigate to the web UI (`/login`) and sign in with your work email and password.
2. Sessions use bearer JWTs stored in browser `sessionStorage`. Signing out or token expiration (`401`) clears the active session and returns to `/login`.
3. **Incident Operator** access includes:
   - **Dashboard (`/dashboard`):** Displays workspace incident counts, status breakdowns, and published SOP count scoped to your workspace.
   - **Incidents (`/incidents`) & New Incident (`/incidents/new`):** Create, edit permitted drafts, submit incidents for processing, inspect AI proposals, and finalize/close incidents strictly after Reviewer approval.
   - **Agent Executions (`/agents`):** Inspect persisted agent stage outputs and provider simulation indicators.
   - Incident Operators **cannot** author or approve SOPs (`/sops`), make Human Review decisions (`/reviews`), or view restricted system-wide reports (`/reports`) or audit logs (`/audit`).

## 2. Creating Incidents and Saving Drafts

Open **New Incident** (`/incidents/new`) to launch the four-step guided intake wizard:

1. **Step 1 — Incident Information:** Enter `title`, `incident_category`, `reporter_role`, fictional `synthetic_subject_alias`, factual `narrative_summary`, and confirm `is_synthetic`. Do **not** guess unstated details.
2. **Step 2 — Additional Context (Optional):** Provide `reported_at_text`, `location_context`, `immediate_safety_concern_reported` (`Unknown`, `Yes`, or `No`), `support_requested`, and `additional_context`.
3. **Step 3 — Validation and Review:** Review entered fields and explicit warnings for intentionally blank optional fields. Click **Save Draft** to persist a `Draft` record (`INC-YYYYMMDD-XXXXXX`) via `POST /api/incidents`, or edit saved draft details later via **Edit Details**.
4. **Step 4 — Submit for Processing:** Choose whether to pause when intake identifies missing fields (`pause_on_needs_info`, enabled by default) and click **Submit Incident for Processing**.

## 3. Handling Missing Information (`Needs Information`)

If `IntakeAgent` detects missing operational fields (`reported_at_text`, `location_context`, `immediate_safety_concern_reported`, or `support_requested`) or contradictory statements:

1. The workflow transitions the incident to **Needs Information** (`needs_information`) rather than guessing facts.
2. Open the incident (`/incidents/:reference_code`), click **Edit Details** in the **Overview** tab, supply the verified clarification fields, and click **Save Changes**.
3. Click **Run AI Workflow** to resume processing through the five-agent pipeline.

## 4. Reading AI Proposals and Simulation Labels

- Inspect the header badge (`Simulated Mock Output` when running in default `mock` mode with `deterministic-v1`, or `Live Provider Output` when Groq is configured by an Administrator).
- Open **Proposed Response** on the incident detail view to review:
  - Operational coordination flags (`routine`, `elevated`, or `immediate_coordination` under `rubric-v1` — **not** clinical risk scores).
  - Step-by-step procedural actions marked either **Grounded** (with SOP IDs) or **Gap / Unsourced** with an explicit `gap_note`.
  - **Missing Information & Gaps** and **Assumptions & Uncertainty Notes**.
- **Critical Rule:** An AI-generated proposal is always labeled *Mandatory Human Review Required* and is **never** final or approved until a Reviewer authorizes it.

## 5. Understanding SOP References

Open the **SOP References** tab to view passages retrieved exclusively from active **Published** SOP versions. Each citation shows:
- `sop_id` and `sop_title`
- Exact `version_number` and `sop_version_id`
- `section_number`, `section_title`, and `page_number` (when present)
- Indexed `chunk_id`, verbatim `excerpt`, and `relevance_score`

If no published SOP matches above the configured threshold, the UI states *No Approved SOP Citations Available* and never fabricates citations.

## 6. Viewing Activity Timelines

Open the **Activity Timeline** tab to inspect the chronological audit log of incident creation, updates, submission, workflow runs, proposal snapshots, Reviewer decisions, finalization, and closure.

## 7. Finalization and Closure

- **Revision Requested:** If a Reviewer requests revisions, update details via **Edit Details** and click **Run AI Workflow**.
- **Approved by Reviewer:** Click **Finalize Incident** and confirm in the dialog (`POST /api/incidents/{ref}/finalize`). Attempting to finalize any unapproved or rejected incident is blocked by the backend (`403 Forbidden`).
- **Close Incident:** Once `Finalized` or `Rejected by Reviewer`, click **Close Incident** to archive the operational workflow state (`Closed`).
