# Full System Audit & End-to-End Verification Report

**Date:** 2026-12-14  
**Auditor:** Automated Verification & Code Audit  
**Scope:** End-to-end audit of Phases 0–10.4 (Backend FastAPI, PostgreSQL/Alembic `0006_concern_assessment`, 5-Agent Orchestrator, Hybrid `ConcernAssessment`, FAISS/Sentence-Transformers RAG, Mock & Groq providers, RBAC, Audit Trail, and React/TypeScript UI).  
**Environment Audited:** `LLM_PROVIDER=mock` (offline deterministic mode), PostgreSQL (`mental_wellness_sop` & `mental_wellness_sop_e2e`), pre-loaded WHO *Psychological First Aid* (2011) SOP knowledge base (`MW-001`–`MW-008`, `112` active FAISS chunks), Chromium Playwright runner, Vitest + Vite production build.

---

## 1. Executive Verdict & Post-Remediation Readiness

- **Pre-Fix Audit Verdict:** Conditional / Needs Defect Remediation (`6` defects identified).
- **Post-Fix Verdict:** **Verified Ready for Staging / Controlled Pilot (All 5 Targeted Defects Fixed & Re-Tested)**
- **Summary:** All **5 prioritized defects (#1–#5)** plus three secondary items (`enforce_assessment_guardrails` upgrade copy, standalone `_mock_triage` prompt heuristic, and `/incidents` & `/reviews` LEVEL 1 escalation visibility) have been resolved and verified by new automated regression tests and full end-to-end suites (**113** backend pytest tests with live PostgreSQL, **12** frontend Vitest tests, clean TypeScript/Vite build, and **7** Chromium Playwright E2E tests). Remaining non-blocking limitations are noted in Section 8.

---

## 2. Features Audited (12/12 Covered)

| # | Audited Feature | Status | Key Verification Source |
| :--- | :--- | :--- | :--- |
| 1 | Incident creation, validation & data handling | **Partial (Defect #6c)** | [IncidentNewPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/IncidentNewPage.tsx), [incident_service.py](file:///d:/Downloads/Mental%20Wellness/backend/app/services/incident_service.py) |
| 2 | Five AI agents & execution sequence | **Pass (Order)** | `intake → triage → sop_retrieval → response_planning → audit` ([orchestrator.py](file:///d:/Downloads/Mental%20Wellness/backend/app/orchestration/orchestrator.py)) |
| 3 | Concern assessment levels (1, 2, 3, 4) | **Partial (Defects #1, #2)** | [rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py), [test_concern_assessment.py](file:///d:/Downloads/Mental%20Wellness/backend/tests/test_concern_assessment.py) |
| 4 | Operational indicators, gaps & contradictions | **Partial (Defects #1, #4)** | [intake_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/intake_agent.py), [rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py) |
| 5 | Deterministic escalation rules & MockProvider | **Partial (Defects #3, #6d)** | [mock_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/mock_provider.py), [triage_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/triage_agent.py) |
| 6 | Groq integration & mock-mode independence | **Pass w/ Minor Gap (Defect #6a)** | [groq_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/groq_provider.py), [test_providers.py](file:///d:/Downloads/Mental%20Wellness/backend/tests/test_providers.py) |
| 7 | SOP retrieval, RAG citations & relevance | **Partial (Defect #5)** | [retrieval.py](file:///d:/Downloads/Mental%20Wellness/backend/app/rag/retrieval.py), live FAISS (`MW-001`–`MW-008`) |
| 8 | Response planning & explanation | **Partial (Defect #3)** | [response_planning_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/response_planning_agent.py) |
| 9 | Mandatory human review & approval restrictions | **Partial (Defect #2)** | [review_service.py](file:///d:/Downloads/Mental%20Wellness/backend/app/services/review_service.py), [reviews.py](file:///d:/Downloads/Mental%20Wellness/backend/app/api/routes/reviews.py) |
| 10 | RBAC permissions across all 4 roles | **Pass** | [permissions.py](file:///d:/Downloads/Mental%20Wellness/backend/app/core/permissions.py), live API RBAC probe |
| 11 | Audit trail, history & SOP version tracking | **Pass** | [audit.py](file:///d:/Downloads/Mental%20Wellness/backend/app/api/routes/audit.py), [sops.py](file:///d:/Downloads/Mental%20Wellness/backend/app/api/routes/sops.py), [incident_service.py](file:///d:/Downloads/Mental%20Wellness/backend/app/services/incident_service.py) |
| 12 | Frontend display of assessment & recommendations | **Pass w/ UX Gap (Defect #6e)** | [ConcernAssessmentCard.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/components/incidents/ConcernAssessmentCard.tsx), [IncidentDetailPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/IncidentDetailPage.tsx), [HumanReviewPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/HumanReviewPage.tsx) |

---

## 3. Automated Suite Verification Results

| Suite | Scope | Command | Result |
| :--- | :--- | :--- | :--- |
| **Post-Fix Re-Verification** | Backend Pytest + Live PostgreSQL | `.\.venv\Scripts\python.exe -m pytest -v` (`TEST_POSTGRES_URL` set) | **113 passed, 0 failed, 0 skipped** (`138.78s`) |
| **Post-Fix Re-Verification** | Frontend Unit & Component Tests | `npm test` (Vitest) | **12 passed, 0 failed** (3 files, `7.93s`) |
| **Post-Fix Re-Verification** | Frontend Production Build | `npm run build` (`tsc -b && vite build`) | **Succeeded** (`4.33s`, `dist/assets/index-Bh3rwpQQ.js` `459.00 kB`) |
| **Post-Fix Re-Verification** | Chromium Playwright E2E | `npx playwright test` (real PostgreSQL + `18000` + `15173`) | **7 passed, 0 failed** (`31.7s`) |

---

## 4. Live E2E Scenario Comparison (Actual vs. Expected)

Executed directly against running FastAPI (`http://127.0.0.1:18000`) + PostgreSQL (`mental_wellness_sop_e2e`) + FAISS (`112` WHO chunks):

| Scenario | Expected Outcome | Actual Outcome | Match? |
| :--- | :--- | :--- | :---: |
| **1. Demo Routine Referral Repro** (`INC-20261214-53B7A3` / `INC-20261214-94704A`, `referral_request`, `immediate_safety_concern_reported=True`, narrative states *"No immediate escalation indicator... coordinator assigned, follow-up scheduled..."*) | Contradiction flagged → `LEVEL 4 — INSUFFICIENT INFORMATION`; existing support & follow-up indicators detected; escalates conflict clearly | `intake_contradictions: []`; classified **`LEVEL 1 — IMMEDIATE HUMAN ATTENTION`**, stuck in `status="needs_information"` (`in_review_queue: false`); missed existing coordinator & follow-up indicators; `proposed_steps[0].is_source_backed=false` | **FAIL (Bugs #1, #2, #3, #4)** |
| **2. Clean Routine Referral** ([06_routine_support_coordination.json](file:///d:/Downloads/Mental%20Wellness/synthetic_data/scenarios/06_routine_support_coordination.json), `INC-20261214-501646`) | `LEVEL 3 — ROUTINE SUPPORT COORDINATION`, `awaiting_human_review`, grounded `MW-004` step | `LEVEL 3 — ROUTINE SUPPORT COORDINATION`, `awaiting_human_review`, retrieved 5x `MW-004` chunks (Sec 9, 5, 1, 6, 4), **but** `proposed_steps[0].is_source_backed=false` (`citation_sop_ids: []`) | **PARTIAL (Bugs #3, #5)** |
| **3. Significant Concern** ([07_significant_concern_prompt_followup.json](file:///d:/Downloads/Mental%20Wellness/synthetic_data/scenarios/07_significant_concern_prompt_followup.json), `INC-20261214-1FF9FA`) | `LEVEL 2 — PROMPT HUMAN FOLLOW-UP`, `escalation_required=false`, no false follow-up indicator | `LEVEL 2 — PROMPT HUMAN FOLLOW-UP`, `awaiting_human_review`, `is_source_backed=true` (`MW-001`), **but** falsely added `"Existing follow-up arrangement noted in supplied context."` from *"No active follow-up arrangement"* | **PARTIAL (Bug #4)** |
| **4. Explicit Immediate Escalation** ([08_immediate_human_attention.json](file:///d:/Downloads/Mental%20Wellness/synthetic_data/scenarios/08_immediate_human_attention.json), `INC-20261214-BDE618`) | `LEVEL 1 — IMMEDIATE HUMAN ATTENTION`, `escalation_required=true`, grounded `MW-003` Sec 7/8 step | `LEVEL 1 — IMMEDIATE HUMAN ATTENTION`, `escalation_required=true`, retrieved 5x `MW-003` (scores `0.8522`–`0.7892`, Sections `4, 2, 5, 1, 12` — missing Sec 7/8), `proposed_steps[0].is_source_backed=false` | **PARTIAL (Bugs #3, #5)** |
| **5. Incomplete Information** ([02_missing_information_recovery.json](file:///d:/Downloads/Mental%20Wellness/synthetic_data/scenarios/02_missing_information_recovery.json), `INC-20261214-5940F0`) | `LEVEL 4 — INSUFFICIENT INFORMATION`, `status="needs_information"`, `missing=["reported_at_text", "location_context", "immediate_safety_concern_reported", "support_requested"]` | Matched Level 4, status, all 4 missing fields, and `MW-007` citation (`0.5478`); `proposed_steps[0].is_source_backed=false` | **PARTIAL (Bug #3)** |
| **6. Contradictory Flag=False** ([03_contradictory_intake.json](file:///d:/Downloads/Mental%20Wellness/synthetic_data/scenarios/03_contradictory_intake.json), `INC-20261214-2C1031`) | `LEVEL 4 — INSUFFICIENT INFORMATION`, contradiction caught, `needs_information`, human escalation flag retained (`true`) | Matched Level 4, contradiction caught, `needs_information`, `escalation_required=true`, retrieved `MW-002` & `MW-001` | **PASS** |
| **7. Existing Support Coordination** ([09_existing_support_coordination.json](file:///d:/Downloads/Mental%20Wellness/synthetic_data/scenarios/09_existing_support_coordination.json), `INC-20261214-88A545`) | `LEVEL 3 — ROUTINE SUPPORT COORDINATION`, existing support + follow-up indicators present, grounded `MW-005`/`MW-004` | Matched Level 3 and both indicators; retrieved `MW-004` & `MW-005` Sec 8 (`0.4837`); `proposed_steps[0].is_source_backed=false` | **PARTIAL (Bug #3)** |
| **8. RBAC / Review / Finalize / Audit** | Strictly enforces all 4 role matrices, self-review block, finalize gate (`403` prior to Reviewer approve → `200` after), timeline, SOP versions | Admin `review_decide=403`; Operator `sop_create/users/rag/audit/reports/review_decide=403`; Reviewer `sop_create/users/rag/audit=403`, `reports=200`, `approve=200`; Auditor `audit/reports/sop_versions=200`, writes `403`; Operator `finalize=200` after approval; `auditor_timeline_count=12` | **PASS** |

---

## 5. Investigation: Why Routine Referral Received `LEVEL 1` with `immediate_safety_concern_reported=True`

Inspection of the persisted database record `INC-20261214-53B7A3` (`"Demo — Routine Support Request"`) and live reproduction `INC-20261214-94704A` identified **both** an intake flag mismatch and a code defect in contradiction detection:

1. **Input State Trigger:** `INC-20261214-53B7A3` was created with `incident_category="referral_request"`, `immediate_safety_concern_reported=True`, `reported_at_text=None`, `location_context=None`, `support_requested=None`, and narrative text: *"No immediate escalation indicator is described in the report. A support coordinator has been assigned, and the next follow-up is scheduled for 18 December 2026."*
2. **Code Root Cause in `IntakeAgent._detect_contradictions` ([intake_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/intake_agent.py#L136-L145)):**
   When `immediate_safety_concern_reported is True`, `_detect_contradictions()` checks ONLY two hardcoded lowercase phrases: `("no immediate safety concern", "non-urgent routine inquiry")`. It completely missed `"no immediate escalation indicator"` in the narrative.
3. **Rule Cascade in `rubric.py` ([rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py#L194-L214)):**
   Because `contradictory_fields` was `[]`, `evaluate_deterministic_concern_assessment()` satisfied Rule 1 (`sig["has_explicit_escalation"] and not sig["has_contradictions"]`), promoting a contradictory routine referral to **`LEVEL 1 — IMMEDIATE HUMAN ATTENTION`**, while simultaneously pausing `incident.status` in `needs_information` due to the 3 missing optional fields.
4. **Contributing UI Factor ([IncidentNewPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/IncidentNewPage.tsx#L380-L395)):**
   Step 2 orders `"Yes — Immediate Concern Reported"` above `"No — Not Reported"` with no Step 3 confirmation warning when `immediate_safety_concern_reported === "yes"` is paired with `referral_request`.

---

## 6. Confirmed Bugs, Root Causes & Files Requiring Correction

### High Severity

1. **Bug #1 — Narrow Literal Contradiction Check Misses Immediate-Escalation Negation**
   - **File:** [backend/app/agents/intake_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/intake_agent.py#L115-L147)
   - **Root Cause:** `_detect_contradictions()` only matches `"no immediate safety concern"` and `"non-urgent routine inquiry"` when `immediate_safety_concern_reported=True`. Phrasings such as `"no immediate escalation"`, `"no immediate concern"`, or `"routine referral"` are ignored.
   - **Recommended Fix:** Expand contradiction detection to negation/non-escalation regexes (`no immediate (safety|escalation|concern|risk|threat)`, `routine (request|inquiry|coordination|referral)`) whenever `immediate_safety_concern_reported=True` (still preserving `escalation_required=True` or immediate contradiction triage alert so genuine safety reports are never silently dropped). Add a Step 3 mismatch warning banner in [IncidentNewPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/IncidentNewPage.tsx).

2. **Bug #2 — `LEVEL 1` Cases with Missing Optional Fields Pause in `needs_information` and Disappear from Human Review Queue**
   - **Files:** [backend/app/orchestration/orchestrator.py](file:///d:/Downloads/Mental%20Wellness/backend/app/orchestration/orchestrator.py#L206-L214), [backend/app/services/review_service.py](file:///d:/Downloads/Mental%20Wellness/backend/app/services/review_service.py#L46-L58)
   - **Root Cause:** `Orchestrator` sets `target_status = IncidentStatus.NEEDS_INFORMATION` whenever `pause_on_needs_info=True` and `intake_out.status == NEEDS_INPUT`, even when `triage_out.concern_assessment.urgency_level == "level_1_immediate_human_attention"`. Because `list_review_queue()` queries strictly `Incident.status == 'awaiting_human_review'`, Level 1 incidents with any blank Step 2 field become invisible in `/reviews`.
   - **Recommended Fix:** Route `LEVEL 1` (`escalation_required=True`) incidents directly to `awaiting_human_review` (or a dedicated priority Escalation Queue visible to Reviewers/Coordinators) with `missing_information` prominently flagged rather than hiding them in `needs_information`.

3. **Bug #3 — `DeterministicMockProvider._mock_response_planning` Hardcodes `["MW-001"]`, Stripping Valid SOP Grounding**
   - **Files:** [backend/app/providers/mock_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/mock_provider.py#L299-L316) (lines 304–310), [backend/app/agents/response_planning_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/response_planning_agent.py#L54-L94)
   - **Root Cause:** `_mock_response_planning` sets `"citation_sop_ids": ["MW-001"]` instead of using `context.get("retrieved_sop_ids")`. When live FAISS returns `MW-002`, `MW-003`, `MW-004`, `MW-005`, or `MW-007` (without `MW-001`), `ResponsePlanningAgent` strips `"MW-001"` as unverified and flips `is_source_backed` to `False` with a false `"No approved published SOP passage available"` gap note.
   - **Recommended Fix:** Use `context.get("retrieved_sop_ids")` in `_mock_response_planning()` (or have `DeterministicMockProvider` emit steps per retrieved SOP ID) so valid RAG passages (`MW-003`, `MW-004`, etc.) remain `is_source_backed=True`.

### Medium Severity

4. **Bug #4 — Negated & Tense-Variant Indicator Matching Errors**
   - **File:** [backend/app/agents/rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py#L60-L150)
   - **Root Cause:** `FOLLOWUP_ARRANGEMENT_MARKERS` matches `"follow-up arrangement"` inside `"No active follow-up arrangement is currently scheduled"` (Scenario 3 false positive), while `EXISTING_SUPPORT_MARKERS` and `FOLLOWUP_ARRANGEMENT_MARKERS` fail on `"coordinator has been assigned"` and `"follow-up is scheduled"` (Scenario 1 false negatives).
   - **Recommended Fix:** Replace substring checks with negation-excluding regular expressions covering `"coordinator (has been|is) assigned"` and `"follow-up (is|has been) scheduled"` while ignoring `"no ... follow-up"` / `"without ... support"`.

5. **Bug #5 — RAG Query Excludes `narrative_summary` and Ranks Metadata Sections Above Procedural Sections**
   - **Files:** [backend/app/orchestration/orchestrator.py](file:///d:/Downloads/Mental%20Wellness/backend/app/orchestration/orchestrator.py#L427-L434), [backend/app/rag/retrieval.py](file:///d:/Downloads/Mental%20Wellness/backend/app/rag/retrieval.py#L85-L135)
   - **Root Cause:** `_build_retrieval_query()` ignores `narrative_summary` and `additional_context`. Furthermore, all 14 SOP sections share identical flat weights in FAISS `IndexFlatIP`, causing Sections `1 (Document Control)` and `4 (Definitions)` to crowd Sections `7 (Procedure / Workflow)` and `8 (Decision Points and Escalation)` out of the top 5 (seen in Scenario 2 & Scenario 4).
   - **Recommended Fix:** Include `narrative_summary` + `additional_context` in `_build_retrieval_query()` and apply lightweight section-type weighting (boosting Sections `7`, `8`, `10`, `5`) during post-FAISS candidate ranking.

6. **Bug #6 — Secondary State & UX Inconsistencies**
   - **`enforce_assessment_guardrails` Upgrade Text Mismatch** ([backend/app/agents/rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py#L285-L315)): When an LLM upgrades deterministic `level_3` to `level_2`, guardrail falls back to deterministic Level 3 rationale text paired with Level 2 label. Ensure rationale updates match `resolved_level` when LLM upgrade passes safety checks.
   - **Draft `null` Clearing Ignored** ([backend/app/services/incident_service.py](file:///d:/Downloads/Mental%20Wellness/backend/app/services/incident_service.py#L261-L279)): `update_incident()` uses `if val is not None:`, ignoring explicit `None` from the frontend when reverting `Immediate Safety Concern` to `unknown` or clearing optional text fields. Switch to `payload.model_fields_set`.
   - **Stale Step-2 `AgentOutput` Citations** ([backend/app/orchestration/orchestrator.py](file:///d:/Downloads/Mental%20Wellness/backend/app/orchestration/orchestrator.py#L188-L210)): `ProposedResponse.concern_assessment` includes post-retrieval `sop_citations`, while the raw `triage` row in `agent_outputs` (Tab 2 JSON inspector) retains `sop_citations: []`. Update the persisted `triage` `AgentOutput` or clearly separate retrieval attribution.
   - **Standalone `_mock_triage` Keyword Heuristic** ([backend/app/providers/mock_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/mock_provider.py#L146-L150)): `"immediate" in prompt.lower()` matches `"no immediate"`. Remove prompt substring check in favor of structured `context`.
   - **Incident List Missing Triage Tier** ([frontend/src/pages/IncidentsPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/IncidentsPage.tsx), `IncidentSummary`): The `/incidents` table shows workflow status but not `urgency_level` / `escalation_required`, preventing operators from spotting Level 1 escalations at a glance.

---

## 7. Prioritized Pre-Deployment Remediation Plan

1. **P0 (Must fix before pilot/deployment):**
   - Fix **Bug #1** (expand contradiction detection + Step 3 mismatch warning).
   - Fix **Bug #2** (do not trap `LEVEL 1` / `escalation_required=True` incidents inside `needs_information` invisible to `/reviews`).
   - Fix **Bug #3** (use actual `retrieved_sop_ids` in `DeterministicMockProvider._mock_response_planning`).
2. **P1 (Recommended before wider testing):**
   - Fix **Bug #4** (negation-aware + passive-tense operational indicator regexes).
   - Fix **Bug #5** (include narrative/context in RAG query + prioritize procedural Sections 7/8/10 over Document Control/Definitions).
   - Fix **Bug #6** (`model_fields_set` for clearing fields in `update_incident`, remove `"immediate" in prompt.lower()`, align Level 2 upgrade wording, surface urgency badge in `IncidentsPage`).

---

## 8. Post-Remediation Defect Status & Remaining Limitations

| Defect | Priority | Status | Verified Fix & Regression Coverage |
| :--- | :---: | :---: | :--- |
| **#1. Contradiction phrase coverage & Step 3 mismatch warning** | High | **FIXED** | Expanded `_NON_IMMEDIATE_OR_ROUTINE_PATTERNS` & `_AFFIRMATIVE_IMMEDIATE_PATTERNS` in [intake_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/intake_agent.py) (`"no immediate escalation"`, `"non-urgent"`, etc.) + Step 3 mismatch alert in [IncidentNewPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/IncidentNewPage.tsx). Verified in `test_concern_assessment.py` & `incidentWorkflow.test.tsx`. |
| **#2. LEVEL 1 visibility & `needs_information` queue bypass** | High | **FIXED** | [orchestrator.py](file:///d:/Downloads/Mental%20Wellness/backend/app/orchestration/orchestrator.py) routes `level_1_immediate_human_attention` directly to `awaiting_human_review` even when `pause_on_needs_info=True` and gaps exist; [review_service.py](file:///d:/Downloads/Mental%20Wellness/backend/app/services/review_service.py) sorts `LEVEL 1` / `escalation_required` first; [IncidentsPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/IncidentsPage.tsx) & [HumanReviewPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/HumanReviewPage.tsx) display `LEVEL 1` escalation badges. |
| **#3. `_mock_response_planning` hardcoded `["MW-001"]` citations** | High | **FIXED** | [mock_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/mock_provider.py) reads `context["retrieved_sop_ids"]` instead of hardcoding `["MW-001"]`; `SuppliedPublishedSOPRetriever` ([sop_retrieval_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/sop_retrieval_agent.py)) splits `_` tokens. Verified with `MW-004` & live `MW-002`/`MW-003` retrieval. |
| **#4. Negation-safe operational indicator & passive wording regexes** | Medium | **FIXED** | Replaced substring checks in [rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py) with clause-aware `has_positive_indicator()`, blocking `"no immediate concern"` / `"no active follow-up arrangement"` while matching `"coordinator has been assigned"` & `"follow-up is scheduled"`. |
| **#5. RAG query narrative enrichment & Sections 7/8 weighting** | Medium | **FIXED** | `PipelineOrchestrator._build_retrieval_query()` includes `narrative_summary` + `additional_context`; `FAISSSOPRetriever.retrieve()` ([retrieval.py](file:///d:/Downloads/Mental%20Wellness/backend/app/rag/retrieval.py)) boosts Sections `7` (`+0.12`), `8` (`+0.12`), and `5`/`10` (`+0.05`) without modifying reported FAISS cosine scores or threshold filtering. Live probe returned `[('MW-003','7'), ('MW-003','5'), ('MW-003','8'), ...]`. |

### Remaining Non-Blocking Limitations
1. **`update_incident()` explicit `null` field clearing** (`backend/app/services/incident_service.py`): Sending explicit `None` in `PUT /api/incidents/{ref}` leaves previously saved non-null text/flag values intact (`if val is not None:`); operators must overwrite with a replacement value rather than clearing back to `null` (switching to `payload.model_fields_set` would allow explicit `null` clears).
2. **SOP citations in both Step-3 `triage` JSON and `ProposedResponse`:** Resolved — `SOPRetrievalAgent` now executes before `TriageAgent`, so both `triage` `AgentOutput` and `ProposedResponse.concern_assessment_json` record verified retrieved `sop_citations`.
3. **Production Deployment Decision Pending:** Hosting optimization (`10.1 GB` container image due to CUDA PyTorch dependencies documented in `docs/deployment/backend-compatibility-report.md`) remains an explicit infrastructure choice before cloud provisioning.

---

## 9. Follow-Up Assessment Refinement (TEST 1 & TEST 2 Resolution)

### Root Causes Analyzed
1. **TEST 1 (Routine referral produced Level 4 when optional fields were omitted):** `IntakeAgent._detect_missing_fields` placed all omitted optional Step 2 fields (`reported_at_text`, `location_context`, `immediate_safety_concern_reported`, `support_requested`) unconditionally into blocking `missing_information`, causing `evaluate_deterministic_concern_assessment()` to classify routine referrals with sufficient narrative context as `LEVEL 4 — INSUFFICIENT INFORMATION`.
2. **TEST 2 (Explicit escalation simultaneously classified `immediate_safety_concern_reported` as confirmed trigger and missing):** When an explicit escalation rule matched in `narrative_summary` while `immediate_safety_concern_reported=None`, `IntakeAgent` still added `"immediate_safety_concern_reported"` to `missing_information`, `rubric.py` appended uncertainty reasons about the omitted field, and `DeterministicMockProvider._mock_triage` emitted synthetic `immediate_safety_concern_reported=True` instead of citing the actual text trigger. Additionally, rule precedence checked `and not sig["has_contradictions"]`, allowing contradictions to demote `LEVEL 1` down to `LEVEL 4`.

### Fixes Implemented
- **Mandatory vs. Optional Field Separation ([schemas/agents.py](file:///d:/Downloads/Mental%20Wellness/backend/app/schemas/agents.py), [intake_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/intake_agent.py), [rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py)):** Separated `MANDATORY_INTAKE_FIELDS` from `OPTIONAL_CONTEXT_FIELDS`, adding `optional_missing_fields` on `IntakeAgentOutput` and `_has_sufficient_operational_context()` so routine referrals with sufficient operational narrative route to **`LEVEL 3 — ROUTINE SUPPORT COORDINATION`** (`awaiting_human_review`) even when optional Step 2 fields are omitted, while sparse or explicitly incomplete records remain `LEVEL 4` / `needs_information`.
- **Mutual Exclusion Between Confirmed Escalation & Missing Status ([intake_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/intake_agent.py), [triage_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/triage_agent.py), [response_planning_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/response_planning_agent.py), [rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py)):** Shared `detect_explicit_escalation()` preserves triggers consistently across all stages; confirmed escalation excludes `"immediate_safety_concern_reported"` from `missing_information`, `optional_missing_fields`, `information_gaps`, and rubric uncertainty notes.
- **Level 1 Precedence & Verbatim Contradiction Preservation ([rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py)):** Explicit escalation triggers always produce **`LEVEL 1 — IMMEDIATE HUMAN ATTENTION`** (`escalation_required=True`) ahead of missing fields and contradictions, while preserving all conflicting statements verbatim in `contradictions` and `uncertainty_explanation` without inventing a resolution. Non-escalation contradictions (e.g., conflicting location/support statements) produce `LEVEL 4`.
- **Mock Provider Data Fidelity ([mock_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/mock_provider.py)):** Updated `_mock_intake`, `_mock_triage`, `_mock_response_planning`, and `_mock_audit` to mirror supplied context (`triggering_facts`, `escalation_triggered`, `retrieved_sop_ids`, `contradictory_fields`, `workflow_status`) instead of fabricating boolean triggers or hardcoded SOPs.

### Latest Post-Fix Verification Results
- **UI Default Category & Concise Intake Fix ([intake_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/intake_agent.py)):** Removed the overly strict `ELEVATED_COORDINATION_CATEGORIES` override and tightened sparse-narrative/missing-detail regex checks in `_has_sufficient_operational_context()` so `distress_report` (the New Incident wizard's default category) and concise complete narratives with omitted optional Step 2 fields do not trigger false `LEVEL 4 — INSUFFICIENT INFORMATION` or `needs_information`.
- **Groq Workflow & 9-Step Order Alignment ([orchestrator.py](file:///d:/Downloads/Mental%20Wellness/backend/app/orchestration/orchestrator.py), [triage_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/triage_agent.py), [response_planning_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/response_planning_agent.py), [rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py), [groq_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/groq_provider.py)):** Aligned execution sequence to `Intake -> deterministic rubric pre-evaluation + FAISS SOPRetrieval -> Triage/ConcernAssessment -> ResponsePlanning -> Audit -> Human Review`, passing actual `narrative_summary`, extracted `operational_indicators`, and retrieved FAISS SOP passage text into Groq for both Concern Assessment and Response Planning, while validating schemas, blocking escalation downgrades, and stripping unverified SOP references.
- **Backend Pytest + Live PostgreSQL:** **120 passed, 0 failed, 0 skipped**.
- **Frontend Vitest + Production Build:** **12 passed, 0 failed**; `tsc -b && vite build` succeeded.
- **Chromium Playwright E2E:** **7 passed, 0 failed**.

---

## 10. Groq Level 1 Grounding & Anti-Fabrication Audit (`INC-20261214-019B4D`)

### Audit Verdict Against Published SOP Passages (`MW-002` & `MW-003`)
Inspecting live Groq `openai/gpt-oss-20b` output (`INC-20261214-019B4D`) against retrieved published chunks revealed an unsupported recommendation conflation:
- **Flagged Claim:** `"Contact duty coordinator and dispatch appropriate emergency services within 15 minutes; do not delay AI proposal generation."`
- **Actual SOP Evidence:**
  - `MW-003` v1.0 Sec. 7 (`mw-003-v1.0-sec7-c0`): `"Contact duty coordinator within 15 minutes for immediate procedural triage. Refer injured individuals immediately to medical or physical first-aid personnel."` (*The 15-minute window applies only to duty coordinator procedural triage, NOT to dispatching emergency services.*)
  - `MW-003` v1.0 Sec. 8 (`mw-003-v1.0-sec8-c0`): `"Direct dispatch to emergency services, medical teams, or child/adult protection agencies supersedes software workflow steps. Never wait for AI proposal generation in a live physical emergency."` (*States that human live dispatch bypasses waiting for AI, without setting a 15-minute emergency-dispatch rule.*)
  - `MW-002` v1.0 Sec. 8 (`mw-002-v1.0-sec8-c0`): Requires immediate human coordinator escalation and never leaving a severely distressed person alone — contains no 15-minute deadline or autonomous emergency-dispatch instruction.
- **Conclusion:** `"dispatch appropriate emergency services within 15 minutes"` was **NOT explicitly supported** by `MW-002` or `MW-003`; Groq also inverted `"Never wait for AI proposal generation"` into `"do not delay AI proposal generation"`, while `MW-003` Sec. 14 (`Approval and Authorization`) outranked Sec. 7/8 (`0.6109` vs `0.4964`) and `content[:260]` truncated Sec. 7 mid-word.

### Fixes Implemented
- **Strict SOP Evidence Verifier ([rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py)):** Added `verify_text_against_sop_passages()` and `extract_sop_derived_instructions()`, blocking unverified deadlines/SLAs, conflated timeframe+emergency-dispatch instructions, unverified phone/hotline contacts, and AI-priority inversions in `enforce_assessment_guardrails()`, replacing rejected LLM text with baseline deterministic SOP-grounded guidance and recording `unsupported_claims_flagged`.
- **Distinct Evidence Provenance ([schemas/agents.py](file:///d:/Downloads/Mental%20Wellness/backend/app/schemas/agents.py), [ConcernAssessmentCard.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/components/incidents/ConcernAssessmentCard.tsx)):** Added and rendered `incident_indicators`, `deterministic_rule_triggers`, `sop_derived_instructions` (with exact SOP version, section, and chunk ID), and `unsupported_claims_flagged` warning banners.
- **Step-Level Planning & Audit Enforcement ([response_planning_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/response_planning_agent.py), [audit_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/audit_agent.py), [triage_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/triage_agent.py), [retrieval.py](file:///d:/Downloads/Mental%20Wellness/backend/app/rag/retrieval.py)):** Verified every `ProceduralStep` and plan summary against cited passages (downgrading unsupported steps to `is_source_backed=False`, `citation_sop_ids=[]`, with explicit `gap_note`), expanded LLM passage context (`content[:550]`), deprioritized boilerplate Sections `1`/`13`/`14` in retrieval ranking (`-0.05` sort adjustment only, preserving reported similarity scores), and flagged unverified claims in `AuditAgent`.
- **Regression Tests Added ([test_concern_assessment.py](file:///d:/Downloads/Mental%20Wellness/backend/tests/test_concern_assessment.py), [incidentWorkflow.test.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/test/incidentWorkflow.test.tsx)):** Verified `test_groq_fabricated_emergency_dispatch_and_deadline_blocked_with_mw002_mw003` and `test_groq_invented_deadline_and_contact_without_sop_support_flagged`.

### Post-Fix Verification Results
- **Backend Pytest Suite (live PostgreSQL):** **124 passed, 0 failed** (`pytest -v`, `165.45s`).
- **Frontend Vitest + Production Build:** **13 passed, 0 failed** (`npm test`); `tsc -b && vite build` succeeded (`7.74s`).
- **Chromium Playwright E2E:** **7 passed, 0 failed** (`npx playwright test`, `33.7s`).

---

## 11. Final System Logic Audit & Defect Remediation

### Root Causes Discovered & Fixed
1. **Frontend Stale Run / Proposal Selection & Navigation Leakage ([IncidentDetailPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/IncidentDetailPage.tsx), [AgentExecutionsPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/AgentExecutionsPage.tsx), [HumanReviewPage.tsx](file:///d:/Downloads/Mental%20Wellness/frontend/src/pages/HumanReviewPage.tsx)):**
   - Backend `/workflows` returns `workflow_runs` sorted oldest-first (`started_at.asc()`) and `proposed_responses` sorted by `version_number` ascending, while `IncidentDetailPage` and `AgentExecutionsPage` read `runs[0]` and `proposals[0]` — rendering stale `v1` runs/proposals after clarification, revision, or provider-switch re-runs. Fixed both views to select the newest run (`runs[runs.length - 1]`) and highest `version_number` proposal.
   - Reset `IncidentDetailPage` local edit/feedback/modal state when `incidentRef` changes and `HumanReviewPage` form rationale/notes when `selectedRef` changes to prevent cross-incident state leakage.
   - Surfaced `workflowsQuery.error`, `reviewHistoryQuery.error`, and `timelineQuery.error` in `AlertBanner`s on `IncidentDetailPage` so errors are never hidden, and added per-step SOP grounding badges and `gap_note` visibility inside `HumanReviewPage`.
2. **Groq `ResponsePlanningAgent` Missing `citation_sop_ids` & Non-Human `responsible_role` ([response_planning_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/response_planning_agent.py), [groq_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/groq_provider.py)):**
   - Live Groq execution (`INC-20261214-EEABDD`) emitted `responsible_role: "AI assistant"` and empty `citation_sop_ids`, causing valid steps to appear ungrounded. Tightened `ResponsePlanningAgent.system_prompt` and `GroqProvider._build_schema_hint` to require authorized human roles (`Duty Coordinator`, `Incident Operator`, `Human Reviewer`) and exact matching `retrieved_sop_ids`, and coerced any AI/non-human role output to a valid human role with explicit audit warning.
3. **Follow-Up Contradiction Gaps & Verbatim Preservation ([intake_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/intake_agent.py)):**
   - Expanded `_detect_contradictions()` to evaluate both `narrative_summary` and `additional_context`, share `EXPLICIT_ESCALATION_POLICY_MARKERS`, and detect conflicting distress, functioning, follow-up, and support claims across initial intake and follow-up records while quoting both conflicting statements verbatim (`Statement 1` vs `Statement 2`).
4. **False Level 2 on Routine `"today"` & Trailing Negations ([rubric.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/rubric.py)):**
   - Tightened bare `today`/`tonight` time-sensitive patterns so routine mentions like `"stopped by today"` stay Level 3 while urgent phrasing (`"outreach is needed today"`, `"same-day"`, `"within hours"`) stays Level 2; added contraction negations (`don't`, `doesn't`, `denies`, `ruled out`, `free of`) and trailing clause negation handling (`"immediate coordinator escalation is not required"`) to `has_positive_indicator()`.
5. **Orchestrator Retrieval Context, Mock Parity, Audit Checks & Atomic Index Pointer ([orchestrator.py](file:///d:/Downloads/Mental%20Wellness/backend/app/orchestration/orchestrator.py), [triage_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/triage_agent.py), [mock_provider.py](file:///d:/Downloads/Mental%20Wellness/backend/app/providers/mock_provider.py), [audit_agent.py](file:///d:/Downloads/Mental%20Wellness/backend/app/agents/audit_agent.py), [ingestion.py](file:///d:/Downloads/Mental%20Wellness/backend/app/rag/ingestion.py)):**
   - Fed `evaluate_deterministic_concern_assessment()` context (`urgency_label`, missing/contradiction/escalation cues) into `SOPRetrievalAgent` so `MW-007` and `MW-003` passages match scenario context directly; aligned `DeterministicMockProvider` fallback flags (`OP-URG-01`, `OP-INC-01`, `OP-CAT-01`, `OP-SUP-01`, `OP-STD-01`) and passage-grounded steps; added `escalation_consistency_verified` and `assessment_validity_verified` checks in `AuditAgent`; preserved and restored `active.json` on post-storage DB commit errors in `ingest_published_sops()`.

### Final Verification Summary
- **Backend Pytest Suite (live PostgreSQL `0006_concern_assessment`):** **127 passed, 0 failed** (`pytest -v`, `146.25s`, including new Scenarios A–E, trailing negation, follow-up contradiction, AI-role coercion, and audit escalation regression tests).
- **Frontend Vitest + Production Build:** **14 passed, 0 failed** (`npm test`); `tsc -b && vite build` succeeded (`4.40s`).
- **Chromium Playwright E2E:** **7 passed, 0 failed** (`npx playwright test`, `32.5s`) against live PostgreSQL, FastAPI, and Vite.
- **Live Scenario A–E End-to-End Parity (`mock/deterministic-v1` vs `groq/openai/gpt-oss-20b`):**
  - Scenario A (Routine Referral): `level_3_routine_support_coordination`, `awaiting_human_review`, SOP citations (`MW-004`/`MW-005`/`MW-003`), Groq `4/4` SOP-backed human-role steps; approved by Reviewer -> `finalized` (`12` timeline events).
  - Scenario B (Significant Concern): `level_2_prompt_human_follow_up`, `awaiting_human_review`, citations (`MW-002`/`MW-004`/`MW-003`/`MW-001`).
  - Scenario C (Explicit Escalation without timestamp/location): `level_1_immediate_human_attention`, `escalation_required=True`, `awaiting_human_review` (never blocked by `needs_information`), citations (`MW-003`/`MW-002`), zero unsupported claims, human `Duty Coordinator`/`Human Reviewer` roles.
  - Scenario D (Incomplete Report): `level_4_insufficient_information`, `needs_information`, auto-retrieved `MW-007` & `MW-001`.
  - Scenario E (Contradictory Follow-up): `level_4_insufficient_information`, `needs_information`, `contradictions=1` preserving both conflicting statements verbatim, retrieved `MW-007`/`MW-005`.
