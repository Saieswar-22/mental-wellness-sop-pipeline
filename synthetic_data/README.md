# Synthetic Data

Contains standalone, strictly fictional synthetic scenario fixtures under `scenarios/` matching the workflows verified in `backend/tests/` and `frontend/e2e/`.

## Fixture Structure

- `scenarios/01_complete_intake_and_sop.json` — Complete distress intake, published `MW-001` SOP excerpt, RAG citation match, Reviewer approval, and finalization.
- `scenarios/02_missing_information_recovery.json` — Incomplete intake triggering `needs_information`, operator clarification update, and workflow recovery.
- `scenarios/03_contradictory_intake.json` — Contradictory narrative vs `immediate_safety_concern_reported` flag (`OP-INC-01`).
- `scenarios/04_no_sop_match.json` — Explicit `no_relevant_source` handling with zero fabricated SOP citations.
- `scenarios/05_review_rejection_and_revision.json` — Reviewer `request_revision` and `reject` decisions enforcing the mandatory human review gate (`403` on finalize attempts).
- `scenarios/06_routine_support_coordination.json` — Routine support request with complete info mapping to `LEVEL 3 — ROUTINE SUPPORT COORDINATION` (human coordination still required).
- `scenarios/07_significant_concern_prompt_followup.json` — Significant concern indicators (category / routine functioning impact / time-sensitive outreach) mapping to `LEVEL 2 — PROMPT HUMAN FOLLOW-UP`.
- `scenarios/08_immediate_human_attention.json` — Explicit synthetic escalation rule mapping to `LEVEL 1 — IMMEDIATE HUMAN ATTENTION` (`escalation_required=true`, non-downgradable).
- `scenarios/09_existing_support_coordination.json` — Existing authorized support & scheduled follow-up indicators mapping to `LEVEL 3 — ROUTINE SUPPORT COORDINATION`.
- `scenarios/10_llm_provider_failure.json` — Provider failure verification (`processing_failed` with zero fabricated assessment or citations).

Local demo user seeding is handled cleanly against an isolated database (`mental_wellness_sop_e2e`) via [scripts/e2e_prepare.py](../scripts/e2e_prepare.py).

> **Policy:** Never place real personal, student, patient, clinical, or sensitive incident data in this directory.
