# Reviewer Manual

> **Human Accountability Role:** Reviewers operate the mandatory human review gate. AI agents cannot approve proposals or finalize incidents; only an authorized **Reviewer** (`review:decide`) may `Approve`, `Request Revision`, or `Reject` a proposed procedural plan.

## 1. Accessing the Human Review Queue

1. Sign in with a Reviewer account (`reviewer`) and open **Human Review** (`/reviews`) from the primary navigation sidebar.
2. The left queue panel (`GET /api/reviews/queue`) lists all incidents currently held in **`Awaiting Human Review`** (`awaiting_human_review`).
3. Note: Incident Operators, Administrators, and Auditors cannot submit review decisions (`403 Forbidden`), and backend rules block any operator from reviewing their own incident.

## 2. Inspecting Proposals and Retrieved SOP Citations

Select any queued incident to inspect:
- **Incident Narrative & Subject Alias:** Factual synthetic/operational intake submitted by the operator.
- **Provider Badge:** Clearly indicates `Simulated Mock Output` or `Live Provider Output`, provider name, and model identifier.
- **Proposed Procedural Plan:** Ordered steps from `ResponsePlanningAgent`, indicating which steps are SOP-grounded and which carry an explicit `gap_note`.
- **Retrieved Published SOP References:** Exact SOP code, title, version (`version_number` / `sop_version_id`), section, page number, chunk excerpt, and cosine similarity score. Verify every proposed step against these verbatim passages.
- **Missing Information & Uncertainty Notes:** Warnings surfaced by `IntakeAgent`, `SOPRetrievalAgent`, and `AuditAgent`.

## 3. Recording Decisions with Mandatory Rationale

Under **Record Reviewer Decision**:
1. Enter a clear **Mandatory Review Rationale** (minimum 5 characters, persisted permanently).
2. Add optional **Additional Reviewer Notes** if guidance is needed for operators.
3. Choose one of three explicit actions and confirm in the verification dialog (press `Escape` or **Cancel** at any time to abort):
   - **Approve Proposal (`approve`):** Transitions the incident to `Approved by Reviewer` (`approved_by_reviewer`), allowing an authorized operator or reviewer to execute finalization.
   - **Request Revision (`request_revision`):** Returns the incident to `Revision Requested` (`revision_requested`) so operators can clarify facts or rerun processing.
   - **Reject Proposal (`reject`):** Transitions the incident to `Rejected by Reviewer` (`rejected_by_reviewer`). Rejected proposals are permanently blocked from finalization (`403 Forbidden`).

## 4. Reviewing Decision History

The **Prior Review History** panel on `/reviews` (and the **Human Review** + **Activity Timeline** tabs on `/incidents/:reference_code`) displays every chronological review decision, actor email/ID, timestamp, rationale, and reviewer notes persisted in PostgreSQL (`human_reviews` and `audit_events`).
