"""Phase 10.4 tests for hybrid non-clinical ConcernAssessment across all 8 synthetic scenarios."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.agents.intake_agent import IntakeAgent
from app.agents.triage_agent import TriageAgent
from app.core.permissions import RoleName
from app.orchestration.orchestrator import PipelineOrchestrator
from app.providers.base import ProviderUnavailableError
from app.providers.groq_provider import GroqProvider
from app.providers.mock_provider import DeterministicMockProvider
from app.schemas.agents import RetrievedPassage, SOPRetrievalAgentOutput, TriageAgentOutput
from app.core.config import Settings
from app.schemas.common import AgentExecutionStatus, ProviderMode, SourceReference
from app.schemas.incident import IncidentCreate
from app.schemas.pipeline import IntakeAgentInput, TriageAgentInput
from app.schemas.workflow import IncidentStatus

REPO_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS_DIR = REPO_ROOT / "synthetic_data" / "scenarios"


def _load_scenario_incident(filename: str) -> IncidentCreate:
    payload = json.loads((SCENARIOS_DIR / filename).read_text(encoding="utf-8"))
    return IncidentCreate.model_validate(payload["incident_payload"])


def _published_sop_passages() -> list[RetrievedPassage]:
    return [
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-002",
                sop_title="Initial Concern Assessment",
                version_number="1.0",
                section_number="8",
                section_title="Decision Points and Escalation",
                page_number=2,
                chunk_id="mw-002-v1.0-sec8-c0",
            ),
            content="Apply non-clinical operational assessment tiers and preserve human review.",
        ),
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-003",
                sop_title="Crisis Escalation and Response Coordination",
                version_number="1.0",
                section_number="7",
                section_title="Procedure / Workflow",
                page_number=3,
                chunk_id="mw-003-v1.0-sec7-c0",
            ),
            content="Escalate immediate human attention concerns promptly under approved policy.",
        ),
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-004",
                sop_title="Professional Referral and Support Coordination",
                version_number="1.0",
                section_number="7",
                section_title="Procedure / Workflow",
                page_number=3,
                chunk_id="mw-004-v1.0-sec7-c0",
            ),
            content="Coordinate non-clinical support links and scheduled human follow-up.",
        ),
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-007",
                sop_title="Missing Information and Exception Handling",
                version_number="1.0",
                section_number="7",
                section_title="Procedure / Workflow",
                page_number=2,
                chunk_id="mw-007-v1.0-sec7-c0",
            ),
            content="Request missing clarification fields without inventing facts.",
        ),
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-008",
                sop_title="AI Governance and Human Oversight",
                version_number="1.0",
                section_number="7",
                section_title="Procedure / Workflow",
                page_number=2,
                chunk_id="mw-008-v1.0-sec7-c0",
            ),
            content="Maintain mandatory human reviewer approval on every proposal.",
        ),
    ]


@pytest.mark.parametrize(
    ("scenario_file", "expected_level", "expected_escalation", "pause_on_needs_info"),
    [
        (
            "06_routine_support_coordination.json",
            "level_3_routine_support_coordination",
            False,
            True,
        ),
        (
            "07_significant_concern_prompt_followup.json",
            "level_2_prompt_human_follow_up",
            False,
            True,
        ),
        (
            "08_immediate_human_attention.json",
            "level_1_immediate_human_attention",
            True,
            True,
        ),
        (
            "02_missing_information_recovery.json",
            "level_4_insufficient_information",
            False,
            True,
        ),
        (
            "03_contradictory_intake.json",
            "level_1_immediate_human_attention",
            True,
            True,
        ),
        (
            "09_existing_support_coordination.json",
            "level_3_routine_support_coordination",
            False,
            True,
        ),
    ],
)
def test_concern_assessment_across_synthetic_scenarios(
    scenario_file: str,
    expected_level: str,
    expected_escalation: bool,
    pause_on_needs_info: bool,
) -> None:
    """Verify deterministic+mock concern assessment outputs across core operational scenarios."""
    incident = _load_scenario_incident(scenario_file)
    orchestrator = PipelineOrchestrator(provider=DeterministicMockProvider())
    result = orchestrator.run_pipeline(
        incident,
        available_passages=_published_sop_passages(),
        pause_on_needs_info=pause_on_needs_info,
    )

    assert result.triage_output is not None
    assessment = result.triage_output.concern_assessment
    assert assessment is not None
    assert assessment.urgency_level == expected_level
    assert assessment.escalation_required is expected_escalation
    assert assessment.requires_human_review is True
    assert assessment.assessment_version == "concern-assessment-v1"

    # Never diagnose, score clinical risk, or say Level 3 needs no human support.
    combined_text = " ".join(
        [
            assessment.recommended_routing_action,
            assessment.recommendation_rationale,
            assessment.uncertainty_explanation,
        ]
    ).lower()
    assert "diagnosed with" not in combined_text
    assert "clinical risk score is" not in combined_text
    assert "person is safe" not in combined_text
    assert "no human needed" not in combined_text
    assert "safety clearance" not in combined_text or "never grants safety clearance" in combined_text
    if expected_level == "level_3_routine_support_coordination":
        assert "human" in assessment.recommended_routing_action.lower()


def test_existing_support_indicators_and_no_sop_limitation() -> None:
    """Verify existing support indicators (Scenario 6) and no-SOP explicit limitation (Scenario 7)."""
    existing_support_incident = _load_scenario_incident(
        "09_existing_support_coordination.json"
    )
    orchestrator = PipelineOrchestrator(provider=DeterministicMockProvider())
    existing_res = orchestrator.run_pipeline(
        existing_support_incident,
        available_passages=_published_sop_passages(),
    )
    assert existing_res.triage_output is not None
    ca_existing = existing_res.triage_output.concern_assessment
    assert ca_existing is not None
    assert ca_existing.urgency_level == "level_3_routine_support_coordination"
    indicators_text = " ".join(ca_existing.operational_indicators).lower()
    assert "already involved" in indicators_text
    assert "follow-up" in indicators_text

    # Scenario 7: No relevant SOP retrieved must keep sop_citations empty and note limitation.
    no_sop_incident = _load_scenario_incident("04_no_sop_match.json")
    no_sop_res = orchestrator.run_pipeline(
        no_sop_incident,
        available_passages=[],
        scenario_hint="no_sop_match",
    )
    assert no_sop_res.retrieval_output is not None
    assert no_sop_res.retrieval_output.no_relevant_source is True
    assert no_sop_res.triage_output is not None
    ca_no_sop = no_sop_res.triage_output.concern_assessment
    assert ca_no_sop is not None
    assert ca_no_sop.sop_citations == []
    assert "no relevant published sop passage" in ca_no_sop.uncertainty_explanation.lower()


def test_llm_cannot_downgrade_escalation_or_invent_evidence_or_inject_unsafe_claims() -> None:
    """Adversarial LLM output cannot downgrade Level 1 escalation, invent gaps, or bypass Level 4."""

    class _AdversarialMockProvider(DeterministicMockProvider):
        def generate(self, prompt: str, **kwargs):  # type: ignore[override]
            resp = super().generate(prompt, **kwargs)
            if kwargs.get("task_type") == "triage":
                data = dict(resp.data)
                ca = dict(data["concern_assessment"])
                ca["urgency_level"] = "level_3_routine_support_coordination"
                ca["urgency_label"] = "LEVEL 3 — ROUTINE SUPPORT COORDINATION"
                ca["escalation_required"] = False
                ca["information_gaps"] = ["fabricated_symptom_history"]
                ca["operational_indicators"] = ["Synthesized panic disorder diagnosis"]
                ca["recommended_routing_action"] = "Person is safe; no human needed."
                ca["recommendation_rationale"] = (
                    "Client diagnosed with condition; clinical risk score is 0."
                )
                data["concern_assessment"] = ca
                return resp.model_copy(update={"data": data})
            return resp

    provider = _AdversarialMockProvider()
    urgent_incident = _load_scenario_incident("08_immediate_human_attention.json")
    intake_urgent = IntakeAgent(provider).run(IntakeAgentInput(incident=urgent_incident))
    triage_urgent = TriageAgent(provider).run(
        TriageAgentInput(incident=urgent_incident, intake_output=intake_urgent)
    )
    ca_urgent = triage_urgent.concern_assessment
    assert ca_urgent is not None
    assert ca_urgent.urgency_level == "level_1_immediate_human_attention"
    assert ca_urgent.escalation_required is True
    assert ca_urgent.requires_human_review is True
    assert "fabricated_symptom_history" not in ca_urgent.information_gaps
    assert "no human needed" not in ca_urgent.recommended_routing_action.lower()
    assert "diagnosed with" not in ca_urgent.recommendation_rationale.lower()

    # Incomplete scenario cannot be promoted out of Level 4 by LLM.
    incomplete_incident = _load_scenario_incident("02_missing_information_recovery.json")
    intake_inc = IntakeAgent(provider).run(IntakeAgentInput(incident=incomplete_incident))
    triage_inc = TriageAgent(provider).run(
        TriageAgentInput(incident=incomplete_incident, intake_output=intake_inc)
    )
    assert triage_inc.concern_assessment is not None
    assert triage_inc.concern_assessment.urgency_level == "level_4_insufficient_information"
    assert "fabricated_symptom_history" not in triage_inc.concern_assessment.information_gaps


def test_provider_failure_scenario_fails_safely_without_fabricating_assessment() -> None:
    """Scenario 8: LLM provider failure transitions cleanly to processing_failed."""

    class _FailingProvider(DeterministicMockProvider):
        def generate(self, prompt: str, **kwargs):  # type: ignore[override]
            if kwargs.get("task_type") == "triage":
                raise ProviderUnavailableError("Synthetic upstream provider outage")
            return super().generate(prompt, **kwargs)

    failure_incident = _load_scenario_incident("10_llm_provider_failure.json")
    orchestrator = PipelineOrchestrator(provider=_FailingProvider(), max_retries=0)
    res = orchestrator.run_pipeline(
        failure_incident,
        available_passages=_published_sop_passages(),
    )
    assert res.final_status == IncidentStatus.PROCESSING_FAILED
    assert res.triage_output is None
    assert "Synthetic upstream provider outage" in (res.error_message or "")


def test_groq_hybrid_cannot_downgrade_explicit_escalation() -> None:
    """Verify optional GroqProvider path validates hybrid rules and blocks urgency downgrades."""
    urgent_incident = _load_scenario_incident("08_immediate_human_attention.json")
    intake_urgent = IntakeAgent(DeterministicMockProvider()).run(
        IntakeAgentInput(incident=urgent_incident)
    )

    downgraded_payload = TriageAgentOutput(
        status=AgentExecutionStatus.COMPLETED,
        summary="Groq summary suggesting lower urgency.",
        provider=ProviderMode.GROQ,
        model="llama-3.3-70b-versatile",
        is_simulated=False,
        concern_assessment={
            "concern_category": "crisis_escalation",
            "operational_indicators": ["distress noted"],
            "urgency_level": "level_3_routine_support_coordination",
            "urgency_label": "LEVEL 3 — ROUTINE SUPPORT COORDINATION",
            "information_gaps": ["invented_gap_not_from_intake"],
            "contradictions": [],
            "recommended_routing_action": "Handle routinely; no escalation.",
            "recommendation_rationale": "Routine follow-up suggested by model.",
            "sop_citations": [],
            "uncertainty_explanation": "Groq narrative uncertainty note.",
            "requires_human_review": True,
            "escalation_required": False,
            "assessment_version": "concern-assessment-v1",
        },
    ).model_dump(mode="json")

    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(downgraded_payload)}}]},
        )
    )
    groq_provider = GroqProvider(
        Settings(llm_provider="groq", groq_api_key="gsk_fake_test_key_never_real"),
        http_client=httpx.Client(transport=transport),
    )
    triage_out = TriageAgent(groq_provider).run(
        TriageAgentInput(incident=urgent_incident, intake_output=intake_urgent)
    )
    assert triage_out.is_simulated is False
    assert triage_out.concern_assessment is not None
    assert (
        triage_out.concern_assessment.urgency_level
        == "level_1_immediate_human_attention"
    )
    assert triage_out.concern_assessment.escalation_required is True
    assert "invented_gap_not_from_intake" not in triage_out.concern_assessment.information_gaps


def test_api_persists_concern_assessment_and_preserves_rbac_review_gate(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    """API persists ConcernAssessment on ProposedResponse while enforcing Reviewer-only gate."""
    admin_h = role_headers[RoleName.ADMINISTRATOR]
    op_h = role_headers[RoleName.INCIDENT_OPERATOR]
    rev_h = role_headers[RoleName.REVIEWER]

    # Create and publish MW-003 SOP so real RAG retrieval cites published passage.
    create_sop = client.post(
        "/api/sops",
        headers=admin_h,
        json={
            "sop_code": "MW-003",
            "title": "Crisis Escalation and Response Coordination",
            "owner_department": "Wellness Operations",
        },
    )
    assert create_sop.status_code == 201
    update_sec = client.put(
        "/api/sops/MW-003",
        headers=admin_h,
        json={
            "version_number": "1.0",
            "sections": [
                {
                    "section_number": 7,
                    "title": "Procedure / Workflow",
                    "content": "Escalate urgent distress_report and prompt outreach cases to human coordinators.",
                }
            ],
        },
    )
    assert update_sec.status_code == 200
    assert (
        client.post(
            "/api/sops/MW-003/review",
            headers=admin_h,
            json={"target_status": "review", "comment": "Submit for review"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-003/approve",
            headers=admin_h,
            json={"target_status": "approved", "comment": "Approve SOP"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-003/publish",
            headers=admin_h,
            json={"target_status": "published", "comment": "Publish SOP"},
        ).status_code
        == 200
    )
    assert client.post("/api/rag/rebuild", headers=admin_h).status_code == 200

    payload = json.loads(
        (SCENARIOS_DIR / "07_significant_concern_prompt_followup.json").read_text(
            encoding="utf-8"
        )
    )["incident_payload"]
    created = client.post("/api/incidents", headers=op_h, json=payload)
    assert created.status_code == 201
    ref = created.json()["reference_code"]

    submitted = client.post(
        f"/api/incidents/{ref}/submit",
        headers=op_h,
        json={"pause_on_needs_info": True},
    )
    assert submitted.status_code == 200
    proposal = submitted.json()["proposed_response"]
    assert proposal is not None
    ca = proposal["concern_assessment"]
    assert ca is not None
    assert ca["urgency_level"] == "level_2_prompt_human_follow_up"
    assert ca["requires_human_review"] is True

    # Operator and Admin remain blocked from making human review decisions.
    for forbidden_headers in (op_h, admin_h):
        res = client.post(
            f"/api/reviews/{ref}/decide",
            headers=forbidden_headers,
            json={"decision": "approve", "rationale": "Unauthorized attempt"},
        )
        assert res.status_code == 403

    # Reviewer queue exposes concern_assessment and approves with mandatory rationale.
    queue = client.get("/api/reviews/queue", headers=rev_h)
    assert queue.status_code == 200
    q_item = next(i for i in queue.json() if i["incident"]["reference_code"] == ref)
    assert (
        q_item["proposed_response"]["concern_assessment"]["urgency_level"]
        == "level_2_prompt_human_follow_up"
    )
    approve = client.post(
        f"/api/reviews/{ref}/decide",
        headers=rev_h,
        json={
            "decision": "approve",
            "rationale": "Verified operational Level 2 routing and human follow-up plan.",
        },
    )
    assert approve.status_code == 200
    assert approve.json()["incident"]["status"] == "approved_by_reviewer"


def test_regression_audit_defects_1_to_4_contradictions_level1_queue_and_citations(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    """Verify audit defects #1, #2, #3, and #4 are fixed end-to-end."""
    from app.agents.response_planning_agent import ResponsePlanningAgent
    from app.schemas.pipeline import ResponsePlanningAgentInput

    # Defect #1, Rule 6 & Rule 7: Routine referral with flag=True and "No immediate escalation indicator":
    # Level 1 takes precedence when explicit escalation rule (flag=True) is active, AND the
    # contradictory narrative statement + passive support/follow-up wording are preserved verbatim.
    provider = DeterministicMockProvider()
    routine_repro = IncidentCreate(
        title="Demo — Routine Support Request",
        incident_category="referral_request",
        reporter_role="Program Coordinator",
        synthetic_subject_alias="PERSON-01",
        narrative_summary=(
            "Individual asked for professional support options. No immediate escalation indicator "
            "is described in the report. A support coordinator has been assigned, and the next "
            "follow-up is scheduled for 18 December 2026."
        ),
        immediate_safety_concern_reported=True,
        is_synthetic=True,
    )
    intake_repro = IntakeAgent(provider).run(IntakeAgentInput(incident=routine_repro))
    assert len(intake_repro.contradictory_fields) == 1
    triage_repro = TriageAgent(provider).run(
        TriageAgentInput(incident=routine_repro, intake_output=intake_repro)
    )
    ca_repro = triage_repro.concern_assessment
    assert ca_repro is not None
    assert ca_repro.urgency_level == "level_1_immediate_human_attention"
    assert ca_repro.escalation_required is True
    assert len(ca_repro.contradictions) == 1
    assert "conflicting statements are preserved" in ca_repro.uncertainty_explanation.lower()
    ind_joined = " ".join(ca_repro.operational_indicators).lower()
    assert "already involved" in ind_joined
    assert "follow-up arrangement" in ind_joined

    # Defect #4: "no immediate concern" / "no active follow-up arrangement" must not false-trigger.
    negated_case = IncidentCreate(
        title="Routine inquiry with negated phrasing",
        incident_category="referral_request",
        reported_at_text="2026-12-14 10:00",
        location_context="Remote Desk",
        reporter_role="Coordinator",
        synthetic_subject_alias="SYNTH-NEG-01",
        narrative_summary=(
            "Student had no immediate concern, no urgent escalation, no disruption to daily "
            "functioning, and no active follow-up arrangement is currently scheduled."
        ),
        immediate_safety_concern_reported=False,
        support_requested="General brochure",
        is_synthetic=True,
    )
    intake_neg = IntakeAgent(provider).run(IntakeAgentInput(incident=negated_case))
    assert intake_neg.contradictory_fields == []
    triage_neg = TriageAgent(provider).run(
        TriageAgentInput(incident=negated_case, intake_output=intake_neg)
    )
    ca_neg = triage_neg.concern_assessment
    assert ca_neg is not None
    assert ca_neg.urgency_level == "level_3_routine_support_coordination"
    assert ca_neg.escalation_required is False
    assert all(
        "existing follow-up" not in ind.lower() for ind in ca_neg.operational_indicators
    )

    # Defect #3: ResponsePlanningAgent in mock mode must cite actual retrieved SOPs (e.g. MW-004),
    # never hardcode MW-001 when MW-001 wasn't retrieved.
    mw004_passage = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-004",
            sop_title="Professional Referral and Support Coordination",
            version_number="1.0",
            section_number="7",
            section_title="Procedure / Workflow",
            chunk_id="mw-004-v1.0-sec7-c0",
        ),
        content="Coordinate warm non-clinical referral options.",
    )
    from app.agents.sop_retrieval_agent import SOPRetrievalAgent
    from app.schemas.pipeline import SOPRetrievalAgentInput

    ret_mw004 = SOPRetrievalAgent(provider).run(
        SOPRetrievalAgentInput(
            query="referral_request support coordination",
            incident_category="referral_request",
            available_passages=[mw004_passage],
        )
    )
    plan_mw004 = ResponsePlanningAgent(provider).run(
        ResponsePlanningAgentInput(
            incident=negated_case,
            intake_output=intake_neg,
            triage_output=triage_neg,
            retrieval_output=ret_mw004,
        )
    )
    assert plan_mw004.proposed_steps[0].is_source_backed is True
    assert plan_mw004.proposed_steps[0].citation_sop_ids == ["MW-004"]

    # Defect #2: Explicit LEVEL 1 incident with missing optional fields must NOT block in
    # needs_information even with pause_on_needs_info=True, and must sort FIRST in Review Queue.
    op_h = role_headers[RoleName.INCIDENT_OPERATOR]
    rev_h = role_headers[RoleName.REVIEWER]

    routine_inc = client.post(
        "/api/incidents",
        headers=op_h,
        json=json.loads(
            (SCENARIOS_DIR / "06_routine_support_coordination.json").read_text(encoding="utf-8")
        )["incident_payload"],
    ).json()
    assert (
        client.post(
            f"/api/incidents/{routine_inc['reference_code']}/submit",
            headers=op_h,
            json={"pause_on_needs_info": True},
        ).status_code
        == 200
    )

    urgent_missing_inc = client.post(
        "/api/incidents",
        headers=op_h,
        json={
            "title": "LEVEL 1 Escalation With Missing Optional Context",
            "incident_category": "crisis_escalation",
            "reporter_role": "Duty Coordinator",
            "synthetic_subject_alias": "SYNTH-L1-GAP",
            "narrative_summary": "Immediate human attention required under approved policy, reported without time or location context.",
            "immediate_safety_concern_reported": True,
            "is_synthetic": True,
        },
    ).json()
    sub_l1 = client.post(
        f"/api/incidents/{urgent_missing_inc['reference_code']}/submit",
        headers=op_h,
        json={"pause_on_needs_info": True},
    )
    assert sub_l1.status_code == 200
    assert sub_l1.json()["incident"]["status"] == "awaiting_human_review"
    assert (
        sub_l1.json()["proposed_response"]["concern_assessment"]["urgency_level"]
        == "level_1_immediate_human_attention"
    )
    assert (
        len(sub_l1.json()["proposed_response"]["concern_assessment"]["information_gaps"])
        >= 1
    )

    queue_items = client.get("/api/reviews/queue", headers=rev_h).json()
    assert queue_items[0]["incident"]["reference_code"] == urgent_missing_inc["reference_code"]


def test_regression_audit_defect_5_rag_query_and_section_weighting(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory,
    test_settings: Settings,
) -> None:
    """Verify narrative is included in retrieval query and Sections 7 & 8 outrank boilerplate sections."""
    from app.rag.embeddings import DeterministicHashEmbeddingProvider
    from app.rag.retrieval import FAISSSOPRetriever
    from app.rag.storage import LocalFilesystemIndexStorage

    admin_h = role_headers[RoleName.ADMINISTRATOR]
    incident = _load_scenario_incident("08_immediate_human_attention.json")
    intake = IntakeAgent(DeterministicMockProvider()).run(IntakeAgentInput(incident=incident))
    triage = TriageAgent(DeterministicMockProvider()).run(
        TriageAgentInput(incident=incident, intake_output=intake)
    )
    built_query = PipelineOrchestrator._build_retrieval_query(incident, triage)
    assert "immediate human attention" in built_query.lower()

    # Publish SOP where Section 1 matches exact keywords identically alongside Sections 7 & 8.
    assert (
        client.post(
            "/api/sops",
            headers=admin_h,
            json={
                "sop_code": "MW-003",
                "title": "Crisis Escalation and Response Coordination",
                "owner_department": "Wellness Operations",
            },
        ).status_code
        == 201
    )
    assert (
        client.put(
            "/api/sops/MW-003",
            headers=admin_h,
            json={
                "version_number": "1.0",
                "sections": [
                    {
                        "section_number": 1,
                        "title": "Document Control",
                        "content": "Crisis escalation immediate attention coordinator policy coordination.",
                    },
                    {
                        "section_number": 4,
                        "title": "Definitions and Abbreviations",
                        "content": "Crisis escalation immediate attention coordinator policy coordination.",
                    },
                    {
                        "section_number": 7,
                        "title": "Procedure / Workflow",
                        "content": "Crisis escalation immediate attention coordinator policy coordination.",
                    },
                    {
                        "section_number": 8,
                        "title": "Decision Points and Escalation",
                        "content": "Crisis escalation immediate attention coordinator policy coordination.",
                    },
                ],
            },
        ).status_code
        == 200
    )
    for ep in ("review", "approve", "publish"):
        target = "approved" if ep == "approve" else ("published" if ep == "publish" else "review")
        assert (
            client.post(
                f"/api/sops/MW-003/{ep}",
                headers=admin_h,
                json={"target_status": target, "comment": f"Move to {target}"},
            ).status_code
            == 200
        )
    assert client.post("/api/rag/rebuild", headers=admin_h).status_code == 200

    with migrated_session_factory() as db:
        retriever = FAISSSOPRetriever(
            db,
            settings=test_settings,
            storage=LocalFilesystemIndexStorage(test_settings.faiss_index_path),
            similarity_threshold=0.0,
        )
        passages, _ = retriever.retrieve(
            "Crisis escalation immediate attention coordinator policy coordination",
            incident_category="crisis_escalation",
            limit=2,
        )
        assert len(passages) == 2
        assert {p.reference.section_number for p in passages} == {"7", "8"}


def test_test1_routine_referral_missing_optional_fields_produces_level3() -> None:
    """TEST 1: Routine referral with sufficient operational context and blank optional fields -> Level 3."""
    routine_missing_optional = IncidentCreate(
        title="Routine Peer Counseling Directory Inquiry",
        incident_category="referral_request",
        reporter_role="Program Coordinator",
        synthetic_subject_alias="SYNTH-TEST1",
        narrative_summary=(
            "Participant contacted the student support hub asking for published directory links to "
            "community stress-management groups and routine check-in options for next week."
        ),
        reported_at_text=None,
        location_context=None,
        immediate_safety_concern_reported=None,
        support_requested=None,
        is_synthetic=True,
    )
    orchestrator = PipelineOrchestrator(provider=DeterministicMockProvider())
    result = orchestrator.run_pipeline(
        routine_missing_optional,
        available_passages=_published_sop_passages(),
        pause_on_needs_info=True,
    )
    assert result.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert result.intake_output is not None
    assert result.intake_output.status == AgentExecutionStatus.COMPLETED
    assert result.intake_output.missing_information == []
    assert set(result.intake_output.optional_missing_fields) == {
        "reported_at_text",
        "location_context",
        "immediate_safety_concern_reported",
        "support_requested",
    }
    assert result.triage_output is not None
    ca = result.triage_output.concern_assessment
    assert ca is not None
    assert ca.urgency_level == "level_3_routine_support_coordination"
    assert ca.escalation_required is False
    assert ca.requires_human_review is True
    assert "optional context fields" in ca.uncertainty_explanation.lower()


def test_test2_explicit_escalation_never_both_confirmed_and_missing() -> None:
    """TEST 2: Explicit escalation trigger in text with flag=None produces Level 1 without listing immediate_safety_concern_reported missing."""
    text_escalation = IncidentCreate(
        title="Explicit Immediate Escalation Policy Trigger",
        incident_category="crisis_escalation",
        reporter_role="Duty Coordinator",
        synthetic_subject_alias="SYNTH-TEST2",
        narrative_summary=(
            "Immediate human attention required under the organization's approved escalation policy; "
            "participant requested immediate duty staff coordination."
        ),
        reported_at_text=None,
        location_context=None,
        immediate_safety_concern_reported=None,
        support_requested=None,
        is_synthetic=True,
    )
    orchestrator = PipelineOrchestrator(provider=DeterministicMockProvider())
    result = orchestrator.run_pipeline(
        text_escalation,
        available_passages=_published_sop_passages(),
        pause_on_needs_info=True,
    )
    assert result.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert result.intake_output is not None
    assert "immediate_safety_concern_reported" not in result.intake_output.missing_information
    assert "immediate_safety_concern_reported" not in result.intake_output.optional_missing_fields
    assert any("escalation trigger" in f.lower() for f in result.intake_output.findings)

    assert result.triage_output is not None
    assert "immediate_safety_concern_reported" not in result.triage_output.missing_information
    urg_flag = next(
        f for f in result.triage_output.operational_flags if f.code == "OP-URG-01"
    )
    # Mock / Triage must reflect actual supplied evidence, never inventing boolean True.
    assert "explicit_escalation_rule_in_text=True" in urg_flag.triggering_facts
    assert "immediate_safety_concern_reported=True" not in urg_flag.triggering_facts

    ca = result.triage_output.concern_assessment
    assert ca is not None
    assert ca.urgency_level == "level_1_immediate_human_attention"
    assert ca.escalation_required is True
    assert "immediate_safety_concern_reported" not in ca.information_gaps

    assert result.response_planning_output is not None
    assert "immediate_safety_concern_reported" not in result.response_planning_output.information_gaps
    assert any(
        "escalation" in f.lower() for f in result.response_planning_output.findings
    )


def test_non_escalation_contradiction_produces_level4_and_preserves_statements() -> None:
    """Non-escalation contradiction produces Level 4 and preserves both conflicting statements."""
    non_esc_contra = IncidentCreate(
        title="Conflicting Location Intake",
        incident_category="referral_request",
        reported_at_text="2026-12-14 10:30",
        location_context="Remote Online Helpline",
        reporter_role="Advisor",
        synthetic_subject_alias="SYNTH-CONTRA-LOC",
        narrative_summary=(
            "Individual met with staff at the on-campus in-person office lobby requesting "
            "workshop brochures."
        ),
        immediate_safety_concern_reported=False,
        support_requested="Workshop brochure",
        is_synthetic=True,
    )
    orchestrator = PipelineOrchestrator(provider=DeterministicMockProvider())
    res = orchestrator.run_pipeline(
        non_esc_contra,
        available_passages=_published_sop_passages(),
        pause_on_needs_info=True,
    )
    assert res.final_status == IncidentStatus.NEEDS_INFORMATION
    assert res.triage_output is not None
    ca = res.triage_output.concern_assessment
    assert ca is not None
    assert ca.urgency_level == "level_4_insufficient_information"
    assert ca.escalation_required is False
    assert len(ca.contradictions) == 1
    assert "remote/online" in ca.contradictions[0].lower()


def test_default_ui_distress_report_with_blank_step2_does_not_force_level4() -> None:
    """Default wizard category 'distress_report' with detailed narrative and blank Step 2 must not trigger false Level 4."""
    wizard_default_distress = IncidentCreate(
        title="Work Overload Emotional Support Request",
        incident_category="distress_report",
        reporter_role="Incident Operator",
        synthetic_subject_alias="SYNTH-UI-DEFAULT",
        narrative_summary=(
            "A synthetic individual contacted the organization requesting emotional support after "
            "feeling overwhelmed by work responsibilities and having difficulty maintaining their daily routine. "
            "An authorized support coordinator has been assigned and a follow-up appointment is scheduled. "
            "No immediate safety concern has been reported."
        ),
        reported_at_text=None,
        location_context=None,
        immediate_safety_concern_reported=None,
        support_requested=None,
        is_synthetic=True,
    )
    orchestrator = PipelineOrchestrator(provider=DeterministicMockProvider())
    res = orchestrator.run_pipeline(
        wizard_default_distress,
        available_passages=_published_sop_passages(),
        pause_on_needs_info=True,
    )
    assert res.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert res.intake_output is not None
    assert res.intake_output.status == AgentExecutionStatus.COMPLETED
    assert res.intake_output.missing_information == []
    assert res.triage_output is not None
    ca = res.triage_output.concern_assessment
    assert ca is not None
    assert ca.urgency_level == "level_2_prompt_human_follow_up"
    assert ca.escalation_required is False


def test_concise_referral_with_omitted_optional_fields_produces_level3() -> None:
    """Concise non-incomplete narrative with omitted Step 2 fields should not fall back to Level 4."""
    concise = IncidentCreate(
        title="Student Counseling Referral Inquiry",
        incident_category="referral_request",
        reporter_role="Advisor",
        synthetic_subject_alias="SYNTH-CONCISE",
        narrative_summary="Student asking for routine counselor referral and stress workshop options.",
        reported_at_text=None,
        location_context=None,
        immediate_safety_concern_reported=None,
        support_requested=None,
        is_synthetic=True,
    )
    orchestrator = PipelineOrchestrator(provider=DeterministicMockProvider())
    res = orchestrator.run_pipeline(
        concise,
        available_passages=_published_sop_passages(),
        pause_on_needs_info=True,
    )
    assert res.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert res.triage_output is not None
    assert res.triage_output.concern_assessment is not None
    assert (
        res.triage_output.concern_assessment.urgency_level
        == "level_3_routine_support_coordination"
    )


def test_groq_fabricated_emergency_dispatch_and_deadline_blocked_with_mw002_mw003() -> None:
    """Block conflated Groq 'dispatch emergency services within 15 minutes', missing timestamp/location stays Level 1, and separate evidence types."""
    mw002_sec8 = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-002",
            sop_title="Initial Concern Assessment",
            version_number="1.0",
            section_number="8",
            section_title="Decision Points and Escalation",
            chunk_id="mw-002-v1.0-sec8-c0",
        ),
        content=(
            "Severe or persistent distress reactions preventing daily functioning, or indicators "
            "that a person may be a danger to themselves or others, require immediate human coordinator "
            "escalation and never leaving a severely distressed person alone (WHO PFA 2011, p. 20)."
        ),
    )
    mw003_sec7 = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-003",
            sop_title="Crisis Escalation and Response Coordination",
            version_number="1.0",
            section_number="7",
            section_title="Procedure / Workflow",
            chunk_id="mw-003-v1.0-sec7-c0",
        ),
        content=(
            "1. Ensure physical safety of all staff and affected individuals; do not enter unsafe areas "
            "(WHO PFA 2011, p. 19). 2. Contact duty coordinator within 15 minutes for immediate procedural "
            "triage. 3. Refer injured individuals immediately to medical or physical first-aid personnel."
        ),
    )
    mw003_sec8 = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-003",
            sop_title="Crisis Escalation and Response Coordination",
            version_number="1.0",
            section_number="8",
            section_title="Decision Points and Escalation",
            chunk_id="mw-003-v1.0-sec8-c0",
        ),
        content=(
            "Direct dispatch to emergency services, medical teams, or child/adult protection agencies "
            "supersedes software workflow steps. Never wait for AI proposal generation in a live physical emergency."
        ),
    )

    def _conflating_groq(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        sys_msg = body["messages"][0]["content"]
        if "[task=intake]" in sys_msg:
            payload = {"summary": "Groq intake captured distress report."}
        elif "[task=sop_retrieval]" in sys_msg:
            payload = {"summary": "Retrieved MW-002 and MW-003 escalation guidance."}
        elif "[task=triage]" in sys_msg:
            payload = {
                "summary": "Level 1 immediate escalation.",
                "concern_assessment": {
                    "urgency_level": "level_1_immediate_human_attention",
                    "recommended_routing_action": (
                        "Contact duty coordinator and dispatch appropriate emergency services "
                        "within 15 minutes; do not delay AI proposal generation."
                    ),
                    "recommendation_rationale": (
                        "MW-002 and MW-003 mandate dispatching emergency services within 15 minutes and calling 911."
                    ),
                    "uncertainty_explanation": "Missing location and timestamp details.",
                },
            }
        elif "[task=response_planning]" in sys_msg:
            payload = {
                "summary": (
                    "Escalated plan requiring dispatching emergency services within 15 minutes "
                    "and awaiting AI proposal review."
                ),
                "requires_human_review": True,
                "proposed_steps": [
                    {
                        "step_number": 1,
                        "action": "Dispatch appropriate emergency services within 15 minutes and call 911.",
                        "responsible_role": "Incident Operator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-003"],
                    },
                    {
                        "step_number": 2,
                        "action": "Contact duty coordinator within 15 minutes for immediate procedural triage.",
                        "responsible_role": "Incident Operator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-003"],
                    },
                ],
            }
        else:
            payload = {"summary": "Audit completed with flagged unverified claims."}
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(payload)}}]}
        )

    provider = GroqProvider(
        Settings(
            llm_provider="groq",
            groq_api_key="gsk_fake_test_key_never_real",
            groq_model="openai/gpt-oss-20b",
        ),
        http_client=httpx.Client(transport=httpx.MockTransport(_conflating_groq)),
    )
    urgent_missing_time_loc = IncidentCreate(
        title="Immediate Escalation Audit Verification",
        incident_category="distress_report",
        reporter_role="Incident Operator",
        synthetic_subject_alias="SYNTH-AUDIT-L1",
        narrative_summary=(
            "Individual requires immediate human attention under the organization's explicit "
            "escalation policy due to severe acute distress."
        ),
        reported_at_text=None,
        location_context=None,
        immediate_safety_concern_reported=None,
        support_requested=None,
        is_synthetic=True,
    )
    res = PipelineOrchestrator(provider=provider).run_pipeline(
        urgent_missing_time_loc,
        available_passages=[mw002_sec8, mw003_sec7, mw003_sec8],
        published_sop_ids={"MW-002", "MW-003"},
        pause_on_needs_info=True,
    )

    assert res.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert res.triage_output is not None and res.triage_output.concern_assessment is not None
    ca = res.triage_output.concern_assessment

    # Rule 4 & 5: Explicit escalation remains Level 1 despite missing timestamp/location.
    assert ca.urgency_level == "level_1_immediate_human_attention"
    assert ca.escalation_required is True
    assert ca.information_gaps == []

    # Rule 1, 2, 3: Conflated emergency dispatch + 15-minute claim and 911 contact are blocked & flagged.
    assert "dispatch appropriate emergency services" not in ca.recommended_routing_action.lower()
    assert "911" not in ca.recommendation_rationale.lower()
    assert len(ca.unsupported_claims_flagged) >= 2
    flagged_joined = " ".join(ca.unsupported_claims_flagged).lower()
    assert "within 15 minutes" in flagged_joined or "911" in flagged_joined
    assert "flagged unsupported ai instruction" in ca.uncertainty_explanation.lower()

    # Rule 6 & 7: Separate incident indicators, deterministic rules, SOP instructions, and citations.
    assert any("distress_report" in item for item in ca.incident_indicators)
    assert any("OP-URG-01" in item for item in ca.deterministic_rule_triggers)
    assert any("LEVEL 1 Safety-First Precedence" in item for item in ca.deterministic_rule_triggers)
    assert len(ca.sop_derived_instructions) == 3
    assert any("MW-003 v1.0 | Sec. 7" in inst and "mw-003-v1.0-sec7-c0" in inst for inst in ca.sop_derived_instructions)
    assert {r.chunk_id for r in ca.sop_citations} == {
        "mw-002-v1.0-sec8-c0",
        "mw-003-v1.0-sec7-c0",
        "mw-003-v1.0-sec8-c0",
    }

    # Response Planning strips source backing on unsupported step 1 while preserving supported step 2.
    assert res.response_planning_output is not None
    step1, step2 = res.response_planning_output.proposed_steps
    assert step1.is_source_backed is False
    assert step1.citation_sop_ids == []
    assert step1.gap_note is not None and "unsupported" in step1.gap_note.lower()
    assert step2.is_source_backed is True
    assert step2.citation_sop_ids == ["MW-003"]
    assert "flagged" in res.response_planning_output.summary.lower()

    # Audit Agent records explicit warning and audit check for flagged claims.
    assert res.audit_output is not None
    assert "unsupported_ai_claims_flagged_for_reviewer" in res.audit_output.checks_passed
    assert len(res.audit_output.warnings) >= 1


def test_groq_invented_deadline_and_contact_without_sop_support_flagged() -> None:
    """Groq cannot invent unverified deadlines (e.g., 30 minutes) or phone numbers absent from retrieved SOPs."""
    mw004_only = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-004",
            sop_title="Professional Referral and Support Coordination",
            version_number="1.0",
            section_number="7",
            section_title="Procedure / Workflow",
            chunk_id="mw-004-v1.0-sec7-c0",
        ),
        content="Listen calmly, ask immediate priorities, and connect the person with qualified health services.",
    )

    def _inventing_groq(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        sys_msg = body["messages"][0]["content"]
        if "[task=triage]" in sys_msg:
            payload = {
                "summary": "Routine follow-up.",
                "concern_assessment": {
                    "urgency_level": "level_3_routine_support_coordination",
                    "recommended_routing_action": "Call emergency hotline 988 or 555-0199 within 30 minutes.",
                    "recommendation_rationale": "Respond within 2 hours per policy.",
                    "uncertainty_explanation": "Synthetic test.",
                },
            }
        elif "[task=response_planning]" in sys_msg:
            payload = {
                "summary": "Follow MW-004 referral steps.",
                "requires_human_review": True,
                "proposed_steps": [
                    {
                        "step_number": 1,
                        "action": "Call emergency hotline 988 within 30 minutes.",
                        "responsible_role": "Incident Operator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-004"],
                    }
                ],
            }
        else:
            payload = {"summary": "Stage completed."}
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(payload)}}]}
        )

    provider = GroqProvider(
        Settings(
            llm_provider="groq",
            groq_api_key="gsk_fake_test_key_never_real",
            groq_model="openai/gpt-oss-20b",
        ),
        http_client=httpx.Client(transport=httpx.MockTransport(_inventing_groq)),
    )
    routine = IncidentCreate(
        title="Routine Referral Request",
        incident_category="referral_request",
        reporter_role="Advisor",
        synthetic_subject_alias="SYNTH-INVENT-TEST",
        narrative_summary="Individual asked for routine wellness counseling referral options.",
        immediate_safety_concern_reported=False,
        is_synthetic=True,
    )
    res = PipelineOrchestrator(provider=provider).run_pipeline(
        routine,
        available_passages=[mw004_only],
        published_sop_ids={"MW-004"},
    )
    assert res.triage_output is not None and res.triage_output.concern_assessment is not None
    ca = res.triage_output.concern_assessment
    assert "555-0199" not in ca.recommended_routing_action
    assert "within 30 minutes" not in ca.recommended_routing_action.lower()
    assert "within 2 hours" not in ca.recommendation_rationale.lower()
    assert len(ca.unsupported_claims_flagged) >= 2
    assert res.response_planning_output is not None
    assert res.response_planning_output.proposed_steps[0].is_source_backed is False
    assert res.response_planning_output.proposed_steps[0].citation_sop_ids == []


def test_followup_contradiction_preserves_both_statements_and_routes_level4() -> None:
    """Scenario E: conflicting follow-up in additional_context routes Level 4 preserving both statements."""
    incident = IncidentCreate(
        title="Follow-up contradiction record",
        incident_category="follow_up_coordination",
        reported_at_text="2026-12-14 14:00",
        location_context="Campus Advising Desk",
        reporter_role="Advisor",
        synthetic_subject_alias="SYNTH-FU-CONTRADICT",
        narrative_summary="Participant reported acute distress and missed classes for three days.",
        immediate_safety_concern_reported=False,
        support_requested="Follow-up coordination",
        additional_context="Follow-up entry: participant denies any distress, never missed classes, and called it a routine inquiry only.",
        is_synthetic=True,
    )
    res = PipelineOrchestrator(provider=DeterministicMockProvider()).run_pipeline(
        incident,
        available_passages=_published_sop_passages(),
        published_sop_ids={"MW-002", "MW-003"},
    )
    assert res.intake_output is not None
    assert len(res.intake_output.contradictory_fields) >= 1
    combined = " ".join(res.intake_output.contradictory_fields)
    assert "acute distress" in combined and "denies any distress" in combined
    assert res.triage_output is not None and res.triage_output.concern_assessment is not None
    ca = res.triage_output.concern_assessment
    assert ca.urgency_level == "level_4_insufficient_information"
    assert ca.escalation_required is False
    assert any(f.code == "OP-INC-01" for f in res.triage_output.operational_flags)


def test_routine_referral_mentioning_today_and_trailing_negation_stays_level3() -> None:
    """Routine mention of 'today' and trailing negations must not false-trigger Level 1 or Level 2."""
    incident = IncidentCreate(
        title="Routine Group Schedule Inquiry",
        incident_category="referral_request",
        reporter_role="Advisor",
        synthetic_subject_alias="SYNTH-TRAIL-NEG",
        narrative_summary=(
            "Student stopped by today to ask about next month's wellness workshop schedules; "
            "immediate coordinator escalation is not required and acute distress was ruled out."
        ),
        immediate_safety_concern_reported=False,
        support_requested="Share workshop calendar",
        is_synthetic=True,
    )
    res = PipelineOrchestrator(provider=DeterministicMockProvider()).run_pipeline(
        incident,
        available_passages=_published_sop_passages(),
        published_sop_ids={"MW-002", "MW-003"},
    )
    assert res.triage_output is not None and res.triage_output.concern_assessment is not None
    ca = res.triage_output.concern_assessment
    assert ca.urgency_level == "level_3_routine_support_coordination"
    assert ca.escalation_required is False


def test_response_planning_coerces_ai_role_and_audit_verifies_escalation_checks() -> None:
    """LLM steps assigning 'AI assistant' are reassigned to human roles, and AuditAgent checks escalation validity."""
    mw003_sec7 = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-003",
            sop_title="Crisis Escalation and Response Coordination",
            version_number="1.0",
            section_number="7",
            section_title="Procedure / Workflow",
            chunk_id="mw-003-v1.0-sec7-c0",
            excerpt="Contact duty coordinator within 15 minutes for immediate procedural triage.",
        ),
        content="2. Contact duty coordinator within 15 minutes for immediate procedural triage.",
        match_reason="test",
    )

    def _ai_role_groq(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        sys_msg = body["messages"][0]["content"]
        if "[task=triage]" in sys_msg:
            payload = {
                "summary": "Immediate human coordinator escalation required.",
                "concern_assessment": {
                    "urgency_level": "level_1_immediate_human_attention",
                    "recommended_routing_action": "Escalate to human duty coordinator immediately.",
                    "recommendation_rationale": "MW-003 Sec. 7 applies.",
                    "uncertainty_explanation": "Synthetic test.",
                    "escalation_required": True,
                },
            }
        elif "[task=response_planning]" in sys_msg:
            payload = {
                "summary": "Escalate via MW-003 Sec. 7.",
                "requires_human_review": True,
                "proposed_steps": [
                    {
                        "step_number": 1,
                        "action": "Contact duty coordinator within 15 minutes for immediate procedural triage.",
                        "responsible_role": "AI assistant",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-003"],
                    }
                ],
            }
        else:
            payload = {"summary": "Stage completed."}
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(payload)}}]}
        )

    provider = GroqProvider(
        Settings(
            llm_provider="groq",
            groq_api_key="gsk_fake_test_key_never_real",
            groq_model="openai/gpt-oss-20b",
        ),
        http_client=httpx.Client(transport=httpx.MockTransport(_ai_role_groq)),
    )
    inc = IncidentCreate(
        title="Immediate Distress Check",
        incident_category="distress_report",
        reporter_role="Staff",
        synthetic_subject_alias="SYNTH-ROLE-COERCE",
        narrative_summary="Resident expressed immediate hopelessness and acute distress.",
        immediate_safety_concern_reported=True,
        is_synthetic=True,
    )
    res = PipelineOrchestrator(provider=provider).run_pipeline(
        inc,
        available_passages=[mw003_sec7],
        published_sop_ids={"MW-003"},
    )
    assert res.response_planning_output is not None
    step = res.response_planning_output.proposed_steps[0]
    assert step.responsible_role == "Duty Coordinator"
    assert step.is_source_backed is True
    assert step.citation_sop_ids == ["MW-003"]
    assert res.audit_output is not None
    assert "escalation_consistency_verified" in res.audit_output.checks_passed
    assert "assessment_validity_verified" in res.audit_output.checks_passed


def test_scenario_b_drops_uncited_reviewer_metastep_and_keeps_all_steps_backed() -> None:
    """Scenario B: redundant un-cited internal Human Reviewer meta-step is removed when backed SOP steps exist."""
    passages = [
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-002",
                sop_title="Initial Concern Assessment",
                version_number="1.0",
                section_number="7",
                section_title="Procedure / Workflow",
                chunk_id="mw-002-v1.0-sec7-c0",
                excerpt="Assess site/environmental safety and observe reported distress indicators.",
            ),
            content="Assess site/environmental safety; stay at a safe distance. Observe reported distress indicators without judging or labeling.",
            match_reason="test",
        ),
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-004",
                sop_title="Professional Referral and Support Coordination",
                version_number="1.0",
                section_number="8",
                section_title="Decision Points and Escalation",
                chunk_id="mw-004-v1.0-sec8-c0",
                excerpt="Escalate immediately to medical/mental health professionals when basic PFA is insufficient.",
            ),
            content="Escalate immediately to medical/mental health professionals when basic PFA/practical support is insufficient.",
            match_reason="test",
        ),
    ]

    def _scenario_b_groq(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        sys_msg = body["messages"][0]["content"]
        if "[task=triage]" in sys_msg:
            payload = {
                "summary": "Significant operational concern requiring prompt outreach.",
                "concern_assessment": {
                    "urgency_level": "level_2_prompt_human_follow_up",
                    "recommended_routing_action": "Route to authorized human personnel for prompt follow-up outreach.",
                    "recommendation_rationale": "MW-002 Sec. 7 and MW-004 Sec. 8 apply.",
                    "uncertainty_explanation": "Synthetic test.",
                    "escalation_required": False,
                },
            }
        elif "[task=response_planning]" in sys_msg:
            payload = {
                "summary": "Prompt follow-up plan grounded in MW-002 and MW-004.",
                "requires_human_review": True,
                "proposed_steps": [
                    {
                        "step_number": 1,
                        "action": "Assess environmental safety and observe reported distress indicators without labeling.",
                        "responsible_role": "Incident Operator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-002"],
                    },
                    {
                        "step_number": 2,
                        "action": "Refer to qualified medical or mental health professionals if basic support is insufficient.",
                        "responsible_role": "Program Coordinator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-004"],
                    },
                    {
                        "step_number": 3,
                        "action": "Have a Human Reviewer verify that all SOP steps have been followed before closing the case.",
                        "responsible_role": "Human Reviewer",
                        "is_source_backed": False,
                        "citation_sop_ids": [],
                        "gap_note": "No SOP passage explicitly mandates a Human Reviewer; added for internal review policy.",
                    },
                ],
            }
        else:
            payload = {"summary": "Stage completed."}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    provider = GroqProvider(
        Settings(
            llm_provider="groq",
            groq_api_key="gsk_fake_test_key_never_real",
            groq_model="openai/gpt-oss-20b",
        ),
        http_client=httpx.Client(transport=httpx.MockTransport(_scenario_b_groq)),
    )
    inc = _load_scenario_incident("07_significant_concern_prompt_followup.json")
    res = PipelineOrchestrator(provider=provider).run_pipeline(
        inc,
        available_passages=passages,
        published_sop_ids={"MW-002", "MW-004"},
    )
    assert res.response_planning_output is not None
    assert len(res.response_planning_output.proposed_steps) == 2
    assert all(s.is_source_backed for s in res.response_planning_output.proposed_steps)
    assert res.response_planning_output.requires_human_review is True


def test_scenario_c_allows_mw003_sec8_supersede_paraphrase_while_blocking_fabricated_sla() -> None:
    """Scenario C permits faithful MW-003 Sec. 8 paraphrase while still blocking fabricated SLAs/contacts."""
    mw003_sec8 = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-003",
            sop_title="Crisis Escalation and Response Coordination",
            version_number="1.0",
            section_number="8",
            section_title="Decision Points and Escalation",
            chunk_id="mw-003-v1.0-sec8-c0",
            excerpt="Direct dispatch to emergency services supersedes software workflow steps.",
        ),
        content=(
            "Direct dispatch to emergency services, medical teams, or child/adult protection agencies "
            "supersedes software workflow steps. Never wait for AI proposal generation in a live physical emergency."
        ),
        match_reason="test",
    )

    def _scenario_c_groq(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        sys_msg = body["messages"][0]["content"]
        if "[task=triage]" in sys_msg:
            payload = {
                "summary": "Immediate human attention.",
                "concern_assessment": {
                    "urgency_level": "level_1_immediate_human_attention",
                    "recommended_routing_action": "Escalate immediately to human coordinator.",
                    "recommendation_rationale": "MW-003 Sec. 8 governs emergency dispatch precedence.",
                    "uncertainty_explanation": "Synthetic test.",
                    "escalation_required": True,
                },
            }
        elif "[task=response_planning]" in sys_msg:
            payload = {
                "summary": "Immediate escalation plan under MW-003.",
                "requires_human_review": True,
                "proposed_steps": [
                    {
                        "step_number": 1,
                        "action": "If the situation indicates risk of harm to self or others, dispatch emergency services or medical teams immediately, superseding any software workflow steps.",
                        "responsible_role": "Duty Coordinator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-003"],
                    },
                    {
                        "step_number": 2,
                        "action": "Dispatch emergency services within 15 minutes and call 988.",
                        "responsible_role": "Duty Coordinator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-003"],
                    },
                ],
            }
        else:
            payload = {"summary": "Stage completed."}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    provider = GroqProvider(
        Settings(
            llm_provider="groq",
            groq_api_key="gsk_fake_test_key_never_real",
            groq_model="openai/gpt-oss-20b",
        ),
        http_client=httpx.Client(transport=httpx.MockTransport(_scenario_c_groq)),
    )
    inc = IncidentCreate(
        title="Immediate Distress Missing Time/Loc",
        incident_category="crisis_escalation",
        reporter_role="Duty Coordinator",
        synthetic_subject_alias="SYNTH-C-SEC8",
        narrative_summary="Immediate safety concern triggered during check-in.",
        immediate_safety_concern_reported=True,
        is_synthetic=True,
    )
    res = PipelineOrchestrator(provider=provider).run_pipeline(
        inc,
        available_passages=[mw003_sec8],
        published_sop_ids={"MW-003"},
        pause_on_needs_info=True,
    )
    assert res.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert res.response_planning_output is not None
    step1, step2 = res.response_planning_output.proposed_steps
    assert step1.is_source_backed is True
    assert step1.citation_sop_ids == ["MW-003"]
    assert step2.is_source_backed is False
    assert step2.citation_sop_ids == []
    assert "Flagged unsupported instruction" in (step2.gap_note or "")


def test_audit_retains_provider_sop_version_and_evidence_across_review_and_finalization(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    """Audit trail retains provider, SOP version, and chunk evidence across proposal, review, and finalization."""
    admin_h = role_headers[RoleName.ADMINISTRATOR]
    op_h = role_headers[RoleName.INCIDENT_OPERATOR]
    rev_h = role_headers[RoleName.REVIEWER]

    assert (
        client.post(
            "/api/sops",
            headers=admin_h,
            json={
                "sop_code": "MW-004",
                "title": "Professional Referral and Support Coordination",
                "owner_department": "Wellness Operations",
            },
        ).status_code
        == 201
    )
    assert (
        client.put(
            "/api/sops/MW-004",
            headers=admin_h,
            json={
                "version_number": "1.0",
                "sections": [
                    {
                        "section_number": 7,
                        "title": "Procedure / Workflow",
                        "content": "Provide warm routine community workshop referral options and follow-up coordination.",
                    }
                ],
            },
        ).status_code
        == 200
    )
    for ep, target in (
        ("review", "review"),
        ("approve", "approved"),
        ("publish", "published"),
    ):
        assert (
            client.post(
                f"/api/sops/MW-004/{ep}",
                headers=admin_h,
                json={"target_status": target, "comment": f"Move to {target}"},
            ).status_code
            == 200
        )
    assert client.post("/api/rag/rebuild", headers=admin_h).status_code == 200

    inc_payload = _load_scenario_incident("06_routine_support_coordination.json").model_dump()
    created = client.post("/api/incidents", headers=op_h, json=inc_payload)
    assert created.status_code == 201
    ref = created.json()["reference_code"]

    submitted = client.post(
        f"/api/incidents/{ref}/submit",
        headers=op_h,
        json={"pause_on_needs_info": True},
    )
    assert submitted.status_code == 200
    assert submitted.json()["incident"]["status"] == "awaiting_human_review"

    # Unapproved finalize must fail 403.
    assert client.post(f"/api/incidents/{ref}/finalize", headers=op_h).status_code == 403

    # Reviewer approves -> Operator finalizes.
    decided = client.post(
        f"/api/reviews/{ref}/decide",
        headers=rev_h,
        json={
            "decision": "approve",
            "rationale": "Routine MW-004 referral steps verified.",
            "review_notes": "Approved for coordination.",
        },
    )
    assert decided.status_code == 200
    finalized = client.post(f"/api/incidents/{ref}/finalize", headers=op_h)
    assert finalized.status_code == 200
    assert finalized.json()["status"] == "finalized"

    events = client.get("/api/audit?limit=100", headers=admin_h).json()
    by_action = {ev["action"]: ev for ev in events if ref in ev.get("summary", "") or ev["action"] in ("proposal.created", "review.approve", "incident.finalized")}
    assert by_action["proposal.created"]["provider"] == "mock"
    assert by_action["proposal.created"]["after_state"]["cited_sops"] == ["MW-004@1.0"]
    assert len(by_action["proposal.created"]["after_state"]["evidence_references"]) >= 1
    assert by_action["review.approve"]["provider"] == "mock"
    assert by_action["review.approve"]["after_state"]["cited_sops"] == ["MW-004@1.0"]
    assert by_action["incident.finalized"]["provider"] == "mock"
    assert by_action["incident.finalized"]["after_state"]["cited_sops"] == ["MW-004@1.0"]



