"""Idempotently seed, publish, and FAISS-index the 8 WHO-grounded SOPs (MW-001..MW-008).

Uses verified guidance from:
  World Health Organization, War Trauma Foundation, and World Vision International (2011).
  Psychological first aid: Guide for field workers. ISBN 978-92-4-154820-5.
  Official URL: https://www.who.int/publications/i/item/9789241548205
  (Chapters 1-4, printed pp. 3-4, 8, 11, 14-16, 18-36, 37-40).

All seeded SOPs strictly remain non-clinical procedural coordination protocols
subject to institutional review and mandatory human review gates.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

WHO_REF_BASE = {
    "title": "Psychological First Aid: Guide for Field Workers",
    "publisher": "World Health Organization (WHO), War Trauma Foundation (WTF), and World Vision International (WVI)",
    "publication_date": "2011 (ISBN 9789241548205)",
    "url": "https://www.who.int/publications/i/item/9789241548205",
}


def _build_14_sections(
    *,
    sop_code: str,
    title: str,
    purpose: str,
    scope: str,
    definitions: str,
    roles: str,
    preconditions: str,
    procedure: str,
    escalation: str,
    documentation: str,
    exceptions: str,
    references_text: str,
    related: str,
) -> list[dict[str, object]]:
    contents = [
        f"Controlled Document ID: {sop_code} | Title: {title} | Version: 1.0 | Status: Published | Classification: Non-Clinical Procedural Coordination Standard Operating Procedure.",
        purpose,
        scope,
        definitions,
        roles,
        preconditions,
        procedure,
        escalation,
        documentation,
        exceptions,
        references_text,
        related,
        "v1.0 — Initial controlled publication grounded in WHO Psychological First Aid: Guide for Field Workers (2011).",
        "Approved and published by System Administrator for RAG retrieval in the Mental Wellness Crisis Response SOP Pipeline; subject to mandatory human Reviewer oversight on every incident.",
    ]
    from app.schemas.sop import STANDARD_SOP_SECTIONS

    return [
        {"section_number": idx + 1, "title": sec_title, "content": contents[idx]}
        for idx, sec_title in enumerate(STANDARD_SOP_SECTIONS)
    ]


WHO_SOP_DEFINITIONS: list[dict[str, object]] = [
    {
        "sop_code": "MW-001",
        "title": "Incident Intake and Registration",
        "owner_department": "Wellness Operations",
        "exact_location": "Chapter 1 Sec. 1.2 (p. 3); Chapter 3 Sec. 3.1-3.2 (pp. 14-16)",
        "sections": {
            "purpose": "Establish a consistent, non-intrusive procedural intake workflow for registering reported distress or coordination incidents without clinical diagnosis or psychological debriefing.",
            "scope": "Applies to authorized Incident Operators and staff registering initial operational reports in the Mental Wellness Crisis Response SOP Pipeline.",
            "definitions": "Non-Intrusive Intake: Practical collection of supplied operational facts without pressuring an individual to recount traumatic details or analyze events chronologically (WHO PFA 2011, p. 3).",
            "roles": "Incident Operator: Captures strictly factual intake fields, marks synthetic/demonstration flags cleanly, and records missing context without guessing. Duty Supervisor: Receives escalation notices when immediate concerns are reported.",
            "preconditions": "Active operator authentication, quiet/private intake environment where applicable (WHO PFA 2011, p. 15), and explicit knowledge of available organizational support contacts (p. 16).",
            "procedure": "1. Introduce yourself by name and organizational role respectfully and calmly (WHO PFA 2011, pp. 14, 22). 2. Record explicitly supplied operational fields: title, category, reporter role, subject alias, narrative summary, reported time, location context, immediate safety concern flag, and support requested. 3. Be honest about what is known and unknown; never invent missing facts or give false assurances (p. 15). 4. Save draft or submit incident into the 5-agent procedural pipeline.",
            "escalation": "If immediate physical injury, active danger, or severe distress where a person may endanger themselves or others is reported, do not delay registration — coordinate immediate emergency/supervisor response per MW-003 (WHO PFA 2011, pp. 19-20).",
            "documentation": "Persist timestamped Incident record, reference code (INC-YYYYMMDD-XXXXXX), actor ID, and IntakeAgent normalized output in PostgreSQL.",
            "exceptions": "When reported_at_text, location_context, immediate_safety_concern_reported, or support_requested are missing, route to Needs Information (MW-007) rather than inferring unstated facts.",
            "references_text": "World Health Organization, War Trauma Foundation & World Vision International (2011). Psychological first aid: Guide for field workers. Section 1.2 (p. 3), Section 3.1 (pp. 14-15), Section 3.2 (p. 16).",
            "related": "MW-002 Initial Concern Assessment; MW-003 Crisis Escalation and Response Coordination; MW-007 Missing Information and Exception Handling.",
        },
    },
    {
        "sop_code": "MW-002",
        "title": "Initial Concern Assessment",
        "owner_department": "Wellness Operations",
        "exact_location": "Chapter 3 Sec. 3.3 'Look' (pp. 18-20) & Sec. 3.5 (pp. 30-36)",
        "sections": {
            "purpose": "Standardize the initial non-clinical situational check ('Look') to identify immediate safety hazards, obvious urgent basic needs, severe distress reactions, and vulnerable individuals requiring priority support.",
            "scope": "Applies to triage and initial operational screening using documented rubric-v1 indicators. Explicitly excludes clinical diagnosis, clinical risk scoring, or safety guarantees.",
            "definitions": "Look Principle: Rapid operational scan checking for (a) environmental safety, (b) obvious urgent basic needs, and (c) serious distress reactions (WHO PFA 2011, pp. 18-19).",
            "roles": "Incident Operator: Records observable situational indicators supplied by reporters. TriageAgent: Applies transparent rubric-v1 flags (OP-URG-01, OP-INC-01, OP-CAT-01, OP-SUP-01, OP-STD-01) citing exact triggering facts. Human Reviewer: Validates appropriateness of priority flags.",
            "preconditions": "Completed intake record (MW-001) and familiarity with local emergency response measures (WHO PFA 2011, Sec. 2.3, p. 11).",
            "procedure": "1. Assess site/environmental safety before approaching; if unsafe, stay at a safe distance and summon emergency help (WHO PFA 2011, p. 19). 2. Check for obvious urgent basic needs (medical injuries, rescue, shelter, water). 3. Observe reported distress indicators without judging or labeling (pp. 15, 20). 4. Screen for individuals needing special attention (WHO PFA 2011, Sec. 3.5, pp. 30-36): unaccompanied children/adolescents, persons with chronic health conditions or disabilities, and persons at risk of discrimination or violence.",
            "escalation": "Severe or persistent distress reactions preventing daily functioning, or indicators that a person may be a danger to themselves or others, require immediate human coordinator escalation and never leaving a severely distressed person alone (WHO PFA 2011, p. 20).",
            "documentation": "Record exact triggering facts behind every rubric-v1 OperationalFlag, uncertainty notes, and vulnerable-context indicators.",
            "exceptions": "When intake fields conflict with narrative urgency cues, trigger OP-INC-01 and route for clarification and human review.",
            "references_text": "World Health Organization, WTF & WVI (2011). Psychological first aid: Guide for field workers. Section 3.3 'Look' (pp. 18-20) and Section 3.5 'People who likely need special attention' (pp. 30-36).",
            "related": "MW-001 Incident Intake and Registration; MW-003 Crisis Escalation and Response Coordination; MW-004 Professional Referral and Support Coordination.",
        },
    },
    {
        "sop_code": "MW-003",
        "title": "Crisis Escalation and Response Coordination",
        "owner_department": "Wellness Operations",
        "exact_location": "Chapter 2 Sec. 2.1 & 2.3 (pp. 8, 11); Chapter 3 Sec. 3.3 (pp. 19-20)",
        "sections": {
            "purpose": "Define safe, prompt human coordination and external emergency escalation procedures when immediate safety concerns, medical emergencies, or severe acute distress are reported.",
            "scope": "Applies whenever immediate_safety_concern_reported is True, OP-URG-01 triggers, or a distressed person cannot safely remain alone.",
            "definitions": "Immediate Procedural Escalation (OP-URG-01): Administrative routing flag directing urgent human coordinator intervention and connection to qualified medical/emergency responders.",
            "roles": "Duty Supervisor / Human Coordinator: Assumes live coordination, contacts emergency/medical services when indicated, and verifies human presence. Human Reviewer: Expedites review of proposed response plans.",
            "preconditions": "Verified local emergency dispatch contacts, medical response roster, and organizational protection contacts maintained per WHO PFA Section 2.3 (p. 11).",
            "procedure": "1. Ensure physical safety of all staff and affected individuals; do not enter unsafe areas (WHO PFA 2011, p. 19). 2. Contact duty coordinator within 15 minutes for immediate procedural triage. 3. Refer injured individuals immediately to medical or physical first-aid personnel (p. 19). 4. For severe acute distress or risk of harm to self/others, ensure the person is not left alone while linking to health personnel or crisis responders (p. 20). 5. Apply calm grounding support (soft tone, quiet space, slow breathing, feet on floor) if safe to do so (pp. 22-23).",
            "escalation": "Direct dispatch to emergency services, medical teams, or child/adult protection agencies supersedes software workflow steps. Never wait for AI proposal generation in a live physical emergency.",
            "documentation": "Log duty supervisor notification timestamps, external emergency handoff times (without sensitive clinical speculation), and Reviewer approval rationale.",
            "exceptions": "If automated pipeline fails or no SOP matches, immediately follow live organizational emergency directory rather than retrying software workflows first.",
            "references_text": "World Health Organization, WTF & WVI (2011). Psychological first aid: Guide for field workers. Sections 2.1 (p. 8), 2.3 (p. 11), 3.3 (pp. 19-20, 22-23).",
            "related": "MW-002 Initial Concern Assessment; MW-004 Professional Referral and Support Coordination; MW-008 AI Governance and Human Oversight.",
        },
    },
    {
        "sop_code": "MW-004",
        "title": "Professional Referral and Support Coordination",
        "owner_department": "Wellness Operations",
        "exact_location": "Chapter 3 Sec. 3.3 'Listen' & 'Link' (pp. 21-28)",
        "sections": {
            "purpose": "Guide calm communication ('Listen') and practical connection ('Link') to basic needs, accurate service information, trusted social supports, and qualified professional care.",
            "scope": "Applies to authorized staff coordinating non-clinical practical assistance and warm referrals following Reviewer approval.",
            "definitions": "Listen & Link: Approaching respectfully, asking needs without pressuring, helping calm, addressing basic needs, giving accurate information, and connecting to loved ones/services (WHO PFA 2011, pp. 18, 21-28).",
            "roles": "Incident Operator / Support Coordinator: Executes Reviewer-approved referral outreach. Reviewer: Verifies every proposed referral step matches published SOP guidance before authorization.",
            "preconditions": "Up-to-date verified service directory (health, mental health, social welfare, shelter, protection) and Reviewer-approved response plan.",
            "procedure": "1. Listen calmly with undivided attention; allow silence and do not pressure storytelling or give false promises (WHO PFA 2011, pp. 15, 21-22). 2. Ask the person's top immediate priorities (p. 22). 3. Help address immediate basic needs (water, safe space, medical meds check) (pp. 24-25, 35). 4. Encourage positive coping strategies (rest, hydration, trusted family/friends, healthy routines) and discourage harmful coping (substance use, isolation) (p. 26). 5. Share simple, verified information specifying the source and reliability; never fabricate answers (pp. 27-28). 6. Connect the person with loved ones, spiritual/community support if desired, or warm handoffs to qualified health/counseling services (pp. 27-28).",
            "escalation": "Escalate immediately to medical/mental health professionals when basic PFA/practical support is insufficient or chronic health/medication needs arise (pp. 20, 35).",
            "documentation": "Record linked service names, contact details given to the person, information source reliability stated, and handoff confirmation.",
            "exceptions": "Respect cultural, religious, and personal boundaries; never impose beliefs or force support on someone who declines help (WHO PFA 2011, pp. 4, 29).",
            "references_text": "World Health Organization, WTF & WVI (2011). Psychological first aid: Guide for field workers. Section 3.3 'Listen' (pp. 21-23) and 'Link' (pp. 24-28).",
            "related": "MW-003 Crisis Escalation and Response Coordination; MW-005 Follow-up and Case Closure.",
        },
    },
    {
        "sop_code": "MW-005",
        "title": "Follow-up and Case Closure",
        "owner_department": "Wellness Operations",
        "exact_location": "Chapter 3 Sec. 3.3-3.4 (pp. 25, 29); Chapter 4 Sec. 4.1-4.3 (pp. 37-40)",
        "sections": {
            "purpose": "Ensure reliable promised follow-up, respectful handoff or conclusion of support, helper self-care reflection, and auditable incident finalization and closure.",
            "scope": "Applies to incidents in Approved by Reviewer, Rejected by Reviewer, or Finalized workflow states.",
            "definitions": "Respectful Closure ('Ending your help'): Explaining transition cleanly, introducing receiving support staff when handing over, confirming follow-up contacts, and wishing the person well (WHO PFA 2011, p. 29).",
            "roles": "Incident Operator: Completes promised follow-up, finalizes Reviewer-approved incidents, and closes cases. Reviewer: Confirms approval/rejection rationale prior to finalization.",
            "preconditions": "Authorized Reviewer decision (approved_by_reviewer or rejected_by_reviewer). Unapproved proposals cannot be finalized (HumanReviewGateError 403).",
            "procedure": "1. Always follow up if follow-up was promised (WHO PFA 2011, p. 25). 2. When transitioning support, explain clearly that your role is concluding, introduce the next responder/service if applicable, and verify the person has clear follow-up details (p. 29). 3. Execute Finalize Incident and Close Incident in the application once coordination steps are documented. 4. Encourage staff rest, healthy work-life boundaries, and operational reflection with supervisors/peers after intense incidents (Chapter 4, pp. 37-40).",
            "escalation": "If follow-up contact reveals worsening distress or unmet urgent safety needs, reopen coordination as a new/updated escalation per MW-003 rather than closing prematurely.",
            "documentation": "Record closure timestamp, finalized_by_id, reviewer approval reference, and follow-up confirmation in PostgreSQL timeline.",
            "exceptions": "Rejected proposals (rejected_by_reviewer) may transition to Closed directly without Finalization, or return via Request Revision.",
            "references_text": "World Health Organization, WTF & WVI (2011). Psychological first aid: Guide for field workers. Section 3.3 (p. 25), Section 3.4 'Ending your help' (p. 29), Chapter 4 'Caring for yourself & your colleagues' (pp. 37-40).",
            "related": "MW-004 Professional Referral and Support Coordination; MW-008 AI Governance and Human Oversight.",
        },
    },
    {
        "sop_code": "MW-006",
        "title": "Confidentiality and Information Management",
        "owner_department": "Governance and Security",
        "exact_location": "Chapter 2 Sec. 2.1 (p. 8); Chapter 3 Sec. 3.1, 3.3 & 3.5 (pp. 15, 22, 34)",
        "sections": {
            "purpose": "Protect individual dignity, privacy, and controlled operational records across intake, SOP storage, logging, and AI provider boundaries.",
            "scope": "Applies to all users (Administrator, Incident Operator, Reviewer, Auditor) and all data handled in local, staging, or external LLM modes.",
            "definitions": "Privacy & Dignity Protection: Keeping a distressed person's story confidential where appropriate and shielding affected persons from unauthorized interviewers or media (WHO PFA 2011, pp. 15, 22, 34).",
            "roles": "All Staff: Follow strict need-to-know RBAC permissions and synthetic-only test data policy. Administrator: Configures log redaction, JWT security, and optional Groq data-governance settings.",
            "preconditions": "Server-side RBAC enforcement, JSON log redaction (REDACTED_KEYS), and HTTPS transport in deployed environments.",
            "procedure": "1. Conduct supportive intake in a quiet, private space away from bystanders and media (WHO PFA 2011, pp. 15, 22). 2. Share incident details only with authorized roles needed for coordination, protecting vulnerable individuals and children from unauthorized exposure (pp. 8, 34). 3. Never enter real personal, student, patient, or health records in development/demo environments (use fictional aliases). 4. Never send real sensitive information to external LLM providers (Groq) without explicit institutional approval.",
            "escalation": "Report suspected unauthorized data disclosure, committed credentials, or accidental real PII entry immediately to the System Administrator for audit review and key/data rotation.",
            "documentation": "All SOP exports, incident mutations, review decisions, and RBAC updates emit immutable AuditEvent logs excluding plaintext passwords, tokens, and narrative_summary text.",
            "exceptions": "Confidentiality must not block life-safety emergency disclosure to qualified responders when imminent serious harm is reported, consistent with organizational policy and verified local law.",
            "references_text": "World Health Organization, WTF & WVI (2011). Psychological first aid: Guide for field workers. Section 2.1 (p. 8), Section 3.1 (p. 15), Section 3.3 (p. 22), Section 3.5 (p. 34). Design reference: ISO 9001:2015 Clause 7.5.",
            "related": "MW-001 Incident Intake and Registration; MW-008 AI Governance and Human Oversight.",
        },
    },
    {
        "sop_code": "MW-007",
        "title": "Missing Information and Exception Handling",
        "owner_department": "Wellness Operations",
        "exact_location": "Chapter 3 Sec. 3.1 (p. 15) & Sec. 3.3 'Give information' (p. 28)",
        "sections": {
            "purpose": "Prevent hallucinated procedures or assumed facts when incident reports are incomplete, contradictory, or lack matching published SOP guidance.",
            "scope": "Applies to IntakeAgent, TriageAgent, SOPRetrievalAgent, ResponsePlanningAgent, and human operators handling Needs Information, Revision Requested, or Processing Failed states.",
            "definitions": "Explicit Uncertainty & No-Result State: Surfacing missing context fields and zero-citation states transparently rather than guessing or inventing SOP passages (WHO PFA 2011, pp. 15, 28).",
            "roles": "Incident Operator: Supplies verified clarifications when paused in Needs Information. SOPRetrievalAgent / ResponsePlanningAgent: Label unsourced gaps explicitly and return no_relevant_source=True when no chunk passes similarity threshold.",
            "preconditions": "pause_on_needs_info enabled on workflow submission and published FAISS RAG index verified via /api/rag/verify.",
            "procedure": "1. Be honest about what is known and unknown; never make up missing facts or promises (WHO PFA 2011, pp. 15, 28). 2. When IntakeAgent detects missing fields or contradictions, pause in Needs Information and surface clarification_questions. 3. Operator updates verified fields via Edit Details and reruns workflow. 4. If SOPRetrievalAgent returns no_relevant_source=True, ResponsePlanningAgent marks all ungrounded steps is_source_backed=False with explicit gap_note and awaits Reviewer judgment.",
            "escalation": "If workflow enters Processing Failed due to provider timeout/rate-limit or unindexed FAISS store, Administrator checks /api/rag/errors and provider status while operators follow fallback live SOPs.",
            "documentation": "Persist missing_information, information_gaps, assumptions, uncertainty_notes, and error traces on ProposedResponse and AgentExecution.",
            "exceptions": "Immediate safety emergencies must be escalated directly per MW-003 without waiting for missing administrative fields to clear.",
            "references_text": "World Health Organization, WTF & WVI (2011). Psychological first aid: Guide for field workers. Section 3.1 (p. 15) and Section 3.3 (p. 28).",
            "related": "MW-001 Incident Intake and Registration; MW-002 Initial Concern Assessment; MW-008 AI Governance and Human Oversight.",
        },
    },
    {
        "sop_code": "MW-008",
        "title": "AI Governance and Human Oversight",
        "owner_department": "Governance and Security",
        "exact_location": "Chapter 1 Sec. 1.2 (p. 3); Chapter 3 Sec. 3.3 (pp. 19-20); ISO 9001:2015 Cl. 7.5",
        "sections": {
            "purpose": "Enforce strict human accountability, non-clinical boundaries, published-only RAG grounding, and separation of duties across all AI-assisted workflow stages.",
            "scope": "Governs all AI agents (Intake, Triage, SOP Retrieval, Response Planning, Audit), mock/Groq provider modes, SOP publication lifecycle, and Human Review Gate decisions.",
            "definitions": "Mandatory Human Review Gate: Server-enforced rule (HumanReviewGateError 403) preventing any incident from reaching Finalized without an authorized Reviewer Approve decision and rationale.",
            "roles": "Administrator: Governs immutable SOP lifecycle and RAG indexing (cannot review incident proposals). Incident Operator: Registers/submits incidents (cannot review own proposals). Reviewer: Approves, rejects, or requests revision with mandatory rationale. Auditor: Performs read-only audit oversight.",
            "preconditions": "Published SOP versions indexed into FAISS, rubric-v1 active, and ProviderBadge visibility enabled in UI.",
            "procedure": "1. Ensure mock mode (is_simulated=True) and live Groq mode both operate strictly as procedural support — never diagnosing, treating, or issuing clinical safety clearances (WHO PFA 2011, pp. 3, 19-20). 2. Ground procedural steps strictly in active Published SOP chunks; exclude Draft/Archived versions from retrieval. 3. AuditAgent checks citation validity and requires_human_review=True on every proposal. 4. Reviewer inspects proposal, retrieved SOP citations, and missing-info warnings before recording rationale and decision.",
            "escalation": "If AuditAgent flags hallucinated citations or unverified SOP versions, Reviewer must reject or request revision and notify the Administrator to audit RAG index integrity (/api/rag/verify).",
            "documentation": "Retain exact sop_version_id, chunk_id, provider, model, is_simulated flag, and human_reviews records permanently even when SOPs are later superseded or archived.",
            "exceptions": "No automated or administrative bypass of HumanReviewGateError is permitted under any workflow state.",
            "references_text": "World Health Organization, WTF & WVI (2011). Psychological first aid: Guide for field workers. Section 1.2 (p. 3), Section 3.3 (pp. 19-20). Document control reference: ISO 9001:2015 Clause 7.5.",
            "related": "MW-001 through MW-007; docs/architecture.md; docs/decisions-and-assumptions.md.",
        },
    },
]


def seed_who_sops(database_url: str, faiss_path: str, *, admin_email: str = "admin-e2e@example.org") -> None:
    os.environ["DATABASE_URL"] = database_url
    os.environ["FAISS_INDEX_PATH"] = faiss_path

    from app.core.config import get_settings
    from app.core.permissions import RoleName
    from app.db.models.sop import SOP
    from app.db.session import get_engine, get_session_factory
    from app.rag.ingestion import ingest_published_sops
    from app.schemas.sop import SOPApprovalAction, SOPCreate, SOPReferenceCreate, SOPSectionData
    from app.schemas.user import UserCreate
    from app.schemas.workflow import SOPStatus
    from app.services.sop_service import (
        add_reference,
        create_sop,
        transition_sop_lifecycle,
        update_version_sections,
    )
    from app.services.user_service import create_user, get_user_by_email
    from sqlalchemy import select

    get_settings.cache_clear()
    get_engine.cache_clear()
    settings = get_settings()

    with get_session_factory()() as db:
        actor = get_user_by_email(db, admin_email)
        if actor is None:
            actor = create_user(
                db,
                UserCreate(
                    email=admin_email,
                    full_name="System Administrator",
                    password=os.environ.get("E2E_SYNTHETIC_PASSWORD", "SyntheticPass123!"),
                    role=RoleName.ADMINISTRATOR,
                ),
            )

        created_count = 0
        for item in WHO_SOP_DEFINITIONS:
            code = str(item["sop_code"])
            existing = db.scalar(select(SOP).where(SOP.sop_code == code))
            if existing is not None:
                continue

            ver = create_sop(
                db,
                SOPCreate(
                    sop_code=code,
                    title=str(item["title"]),
                    owner_department=str(item["owner_department"]),
                ),
                actor=actor,
            )
            raw_sec = dict(item["sections"])  # type: ignore[arg-type]
            sections_payload = [
                SOPSectionData.model_validate(s)
                for s in _build_14_sections(sop_code=code, title=str(item["title"]), **raw_sec)
            ]
            update_version_sections(db, ver.id, sections_payload, actor=actor)
            add_reference(
                db,
                ver.id,
                SOPReferenceCreate(
                    exact_location=str(item["exact_location"]),
                    **WHO_REF_BASE,
                ),
                actor=actor,
            )
            for target_status, comment in (
                (SOPStatus.REVIEW, f"Submitted {code} v1.0 grounded in WHO PFA (2011) for review."),
                (SOPStatus.APPROVED, f"Approved {code} v1.0 for controlled publication."),
                (SOPStatus.PUBLISHED, f"Published {code} v1.0 into active knowledge base."),
            ):
                transition_sop_lifecycle(
                    db,
                    code,
                    SOPApprovalAction(target_status=target_status, comment=comment),
                    expected_targets=(target_status,),
                    actor=actor,
                )
            created_count += 1

        job = ingest_published_sops(
            db,
            settings=settings,
            actor=actor,
            job_type="full_rebuild",
        )
        print(
            f"[{database_url.rsplit('/', 1)[-1]}] Created {created_count} new WHO SOP(s); "
            f"FAISS rebuild status={job.status}, active_chunks={job.chunk_count}, index_version={job.index_version}"
        )


def main() -> None:
    target_db = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop_e2e",
    )
    target_faiss = os.environ.get(
        "FAISS_INDEX_PATH",
        str(BACKEND_DIR / "data" / "e2e_faiss_index"),
    )
    admin_email = os.environ.get("SEED_ADMIN_EMAIL", "admin-e2e@example.org")
    seed_who_sops(target_db, target_faiss, admin_email=admin_email)


if __name__ == "__main__":
    main()
