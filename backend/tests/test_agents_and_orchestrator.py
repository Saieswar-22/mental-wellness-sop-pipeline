"""Unit and integration tests for Phase 3 agents, rubric-v1, orchestrator, and DB persistence."""

from __future__ import annotations

import json
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.audit_agent import AuditAgent
from app.agents.intake_agent import IntakeAgent
from app.agents.response_planning_agent import ResponsePlanningAgent
from app.agents.rubric import RUBRIC_VERSION
from app.agents.sop_retrieval_agent import SOPRetrievalAgent
from app.agents.triage_agent import TriageAgent
from app.core.config import Settings
from app.core.permissions import RoleName
from app.db.models.agent_execution import AgentExecution, AgentOutput, WorkflowRun
from app.db.models.audit import AuditEvent
from app.orchestration.orchestrator import HumanReviewGateError, PipelineOrchestrator
from app.providers.groq_provider import GroqProvider
from app.providers.mock_provider import DeterministicMockProvider
from app.schemas.agents import (
    AuditAgentOutput,
    IntakeAgentOutput,
    ProceduralStep,
    ResponsePlanningAgentOutput,
    RetrievedPassage,
    SOPRetrievalAgentOutput,
    TriageAgentOutput,
)
from app.schemas.common import AgentExecutionStatus, AgentName, ProviderMode, SourceReference
from app.schemas.incident import IncidentCreate
from app.schemas.pipeline import (
    AuditAgentInput,
    IntakeAgentInput,
    ResponsePlanningAgentInput,
    SOPRetrievalAgentInput,
    TriageAgentInput,
)
from app.schemas.workflow import IncidentStatus


def _complete_incident() -> IncidentCreate:
    return IncidentCreate(
        title="Synthetic Distress Report Coordination",
        incident_category="distress_report",
        reported_at_text="2026-12-13 10:15 local",
        location_context="Residence Hall Common Area (Synthetic)",
        reporter_role="Resident Advisor",
        synthetic_subject_alias="SYNTH-CASE-301",
        narrative_summary=(
            "Synthetic report: student expressed acute stress during a check-in "
            "and requested information about organizational support resources."
        ),
        immediate_safety_concern_reported=True,
        support_requested="Coordinator callback and referral options",
        is_synthetic=True,
    )


def _published_passages() -> list[RetrievedPassage]:
    return [
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-001",
                sop_title="Incident Intake and Registration",
                version_number="1.0",
                section_number="7",
                section_title="Procedure / Workflow",
                page_number=2,
                chunk_id="mw-001-v1-s7-c1",
            ),
            content="Record operational intake fields and verify coordinator escalation routing for distress_report.",
        ),
        RetrievedPassage(
            reference=SourceReference(
                sop_id="MW-003",
                sop_title="Crisis Escalation and Response Coordination",
                version_number="1.2",
                section_number="8",
                section_title="Decision Points and Escalation",
                page_number=4,
                chunk_id="mw-003-v12-s8-c2",
            ),
            content="Notify the designated on-duty coordinator promptly when immediate concern is flagged.",
        ),
    ]


def test_intake_agent_complete_missing_and_contradictory_mock() -> None:
    agent = IntakeAgent(DeterministicMockProvider())

    complete_out = agent.run(IntakeAgentInput(incident=_complete_incident()))
    assert complete_out.status == AgentExecutionStatus.COMPLETED
    assert complete_out.missing_information == []
    assert complete_out.contradictory_fields == []
    assert complete_out.is_simulated is True

    missing_incident = IncidentCreate(
        title="Synthetic Incomplete Intake",
        incident_category="referral_request",
        reporter_role="Staff Member",
        synthetic_subject_alias="SYNTH-CASE-302",
        narrative_summary="Synthetic concern reported without time or location details.",
        is_synthetic=True,
    )
    missing_out = agent.run(IntakeAgentInput(incident=missing_incident))
    assert missing_out.status == AgentExecutionStatus.NEEDS_INPUT
    assert "reported_at_text" in missing_out.missing_information
    assert "location_context" in missing_out.missing_information
    assert "immediate_safety_concern_reported" in missing_out.missing_information
    assert len(missing_out.clarification_questions) >= 3

    contradictory_incident = IncidentCreate(
        title="Synthetic Contradictory Intake",
        incident_category="distress_report",
        reported_at_text="Today 11:00",
        location_context="Campus Office (Synthetic)",
        reporter_role="Coordinator",
        synthetic_subject_alias="SYNTH-CASE-303",
        narrative_summary="Reporter called emergency services due to an immediate safety concern.",
        immediate_safety_concern_reported=False,
        support_requested="Follow-up",
        is_synthetic=True,
    )
    contra_out = agent.run(IntakeAgentInput(incident=contradictory_incident))
    assert contra_out.status == AgentExecutionStatus.NEEDS_INPUT
    assert len(contra_out.contradictory_fields) == 1
    assert contra_out.requires_human_review is True


def test_triage_agent_applies_non_clinical_rubric_v1() -> None:
    provider = DeterministicMockProvider()
    intake_out = IntakeAgent(provider).run(
        IntakeAgentInput(incident=_complete_incident())
    )
    triage_out = TriageAgent(provider).run(
        TriageAgentInput(incident=_complete_incident(), intake_output=intake_out)
    )

    assert triage_out.rubric_version == RUBRIC_VERSION
    assert "Not a clinical diagnosis" in triage_out.non_clinical_disclaimer
    flag_codes = {flag.code for flag in triage_out.operational_flags}
    assert "OP-URG-01" in flag_codes
    assert "OP-CAT-01" in flag_codes
    assert all(flag.triggering_facts for flag in triage_out.operational_flags)


def test_sop_retrieval_rejects_draft_archived_and_handles_no_result() -> None:
    provider = DeterministicMockProvider()
    agent = SOPRetrievalAgent(provider)

    # Empty retrieval returns explicit no-result state without inventing citations.
    empty_out = agent.run(
        SOPRetrievalAgentInput(
            query="distress report coordination",
            incident_category="distress_report",
            available_passages=[],
        )
    )
    assert empty_out.no_relevant_source is True
    assert empty_out.passages == []
    assert empty_out.source_references == []
    assert len(empty_out.missing_information) >= 1

    # Draft/archived passages must be excluded while published ones are kept.
    draft_passage = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-999",
            sop_title="Draft Procedure",
            version_number="0.1-draft",
            section_title="Draft Section",
        ),
        content="Draft distress_report text that must never be retrieved.",
    )
    mixed = [*_published_passages(), draft_passage]
    filtered_out = agent.run(
        SOPRetrievalAgentInput(
            query="distress_report coordinator escalation",
            incident_category="distress_report",
            available_passages=mixed,
        )
    )
    assert filtered_out.no_relevant_source is False
    retrieved_ids = {p.reference.sop_id for p in filtered_out.passages}
    assert "MW-999" not in retrieved_ids
    assert "MW-001" in retrieved_ids or "MW-003" in retrieved_ids


def test_response_planning_strips_hallucinated_citations_and_requires_review() -> None:
    class _HallucinatingMock(DeterministicMockProvider):
        def generate(self, prompt: str, **kwargs):  # type: ignore[override]
            resp = super().generate(prompt, **kwargs)
            if kwargs.get("task_type") == "response_planning":
                data = dict(resp.data)
                data["proposed_steps"] = [
                    {
                        "step_number": 1,
                        "action": "Follow undocumented fabricated policy.",
                        "responsible_role": "Incident Operator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-FAKE-999"],
                        "gap_note": None,
                    }
                ]
                return resp.model_copy(update={"data": data})
            return resp

    provider = _HallucinatingMock()
    incident = _complete_incident()
    intake_out = IntakeAgent(provider).run(IntakeAgentInput(incident=incident))
    triage_out = TriageAgent(provider).run(
        TriageAgentInput(incident=incident, intake_output=intake_out)
    )
    retrieval_out = SOPRetrievalAgent(provider).run(
        SOPRetrievalAgentInput(
            query="distress_report",
            incident_category=incident.incident_category,
            available_passages=[],
        )
    )
    plan_out = ResponsePlanningAgent(provider).run(
        ResponsePlanningAgentInput(
            incident=incident,
            intake_output=intake_out,
            triage_output=triage_out,
            retrieval_output=retrieval_out,
        )
    )
    assert plan_out.requires_human_review is True
    assert plan_out.proposed_steps[0].citation_sop_ids == []
    assert plan_out.proposed_steps[0].is_source_backed is False
    assert plan_out.proposed_steps[0].gap_note is not None


def test_audit_agent_detects_unverified_citations() -> None:
    provider = DeterministicMockProvider()
    incident = _complete_incident()
    intake_out = IntakeAgent(provider).run(IntakeAgentInput(incident=incident))
    triage_out = TriageAgent(provider).run(
        TriageAgentInput(incident=incident, intake_output=intake_out)
    )
    retrieval_out = SOPRetrievalAgent(provider).run(
        SOPRetrievalAgentInput(
            query="distress_report",
            incident_category=incident.incident_category,
            available_passages=[],
        )
    )
    tampered_plan = ResponsePlanningAgentOutput(
        status=AgentExecutionStatus.COMPLETED,
        summary="Tampered citation check",
        proposed_steps=[
            ProceduralStep(
                step_number=1,
                action="Step with unretrieved SOP",
                responsible_role="Incident Operator",
                is_source_backed=True,
                citation_sop_ids=["MW-008"],
            )
        ],
        provider=ProviderMode.MOCK,
        model="deterministic-v1",
        is_simulated=True,
    )
    audit_out = AuditAgent(provider).run(
        AuditAgentInput(
            workflow_status=IncidentStatus.AWAITING_HUMAN_REVIEW,
            intake_output=intake_out,
            triage_output=triage_out,
            retrieval_output=retrieval_out,
            planning_output=tampered_plan,
            human_review_approved=False,
        )
    )
    assert audit_out.citations_verified is False
    assert audit_out.workflow_complete is False
    assert any("unverified_citations:MW-008" in c for c in audit_out.checks_failed)


def test_orchestrator_end_to_end_mock_persists_to_db(db_session: Session) -> None:
    orchestrator = PipelineOrchestrator(
        provider=DeterministicMockProvider(),
        db=db_session,
    )
    result = orchestrator.run_pipeline(
        _complete_incident(),
        available_passages=_published_passages(),
        published_sop_ids={"MW-001", "MW-003"},
    )

    assert result.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert result.is_simulated is True
    assert result.provider == ProviderMode.MOCK
    assert len(result.executions) == 5
    assert [ex.agent_name for ex in result.executions] == [
        AgentName.INTAKE,
        AgentName.SOP_RETRIEVAL,
        AgentName.TRIAGE,
        AgentName.RESPONSE_PLANNING,
        AgentName.AUDIT,
    ]
    assert result.audit_output is not None
    assert result.audit_output.workflow_complete is True
    assert result.audit_output.citations_verified is True
    assert result.audit_output.human_review_verified is False

    # Verify DB persistence of WorkflowRun, 5 AgentExecutions, 5 AgentOutputs, AuditEvent.
    assert result.workflow_run_id is not None
    wf = db_session.get(WorkflowRun, result.workflow_run_id)
    assert wf is not None
    assert wf.status == IncidentStatus.AWAITING_HUMAN_REVIEW.value

    exec_rows = list(
        db_session.scalars(
            select(AgentExecution).where(AgentExecution.workflow_run_id == wf.id)
        ).all()
    )
    assert len(exec_rows) == 5
    output_rows = list(db_session.scalars(select(AgentOutput)).all())
    assert len(output_rows) == 5

    audit_events = list(
        db_session.scalars(
            select(AuditEvent).where(AuditEvent.trace_id == result.trace_id)
        ).all()
    )
    assert len(audit_events) == 1
    assert audit_events[0].action == "workflow.completed"


def test_orchestrator_missing_sop_and_needs_info_pause(db_session: Session) -> None:
    orchestrator = PipelineOrchestrator(
        provider=DeterministicMockProvider(),
        db=db_session,
    )
    incomplete = IncidentCreate(
        title="Synthetic Missing Context Case",
        incident_category="referral_request",
        reporter_role="Staff Advisor",
        synthetic_subject_alias="SYNTH-CASE-304",
        narrative_summary="Synthetic referral inquiry missing time and location fields.",
        is_synthetic=True,
    )
    res = orchestrator.run_pipeline(
        incomplete,
        available_passages=[],
        pause_on_needs_info=True,
    )
    assert res.final_status == IncidentStatus.NEEDS_INFORMATION
    assert res.retrieval_output is not None
    assert res.retrieval_output.no_relevant_source is True
    assert res.response_planning_output is not None
    assert res.response_planning_output.proposed_steps[0].is_source_backed is False


def test_orchestrator_retries_transient_error_and_handles_persistent_failure(
    db_session: Session,
) -> None:
    attempts = {"count": 0}

    def _flaky_then_ok(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        body = json.loads(request.content.decode("utf-8"))
        sys_content = body["messages"][0]["content"]
        if attempts["count"] == 1:
            raise httpx.ReadTimeout("transient timeout on intake")

        if "[task=intake]" in sys_content:
            payload = IntakeAgentOutput(
                status=AgentExecutionStatus.COMPLETED,
                summary="Groq intake ok",
                provider=ProviderMode.GROQ,
                model="llama-3.3-70b-versatile",
                is_simulated=False,
            ).model_dump(mode="json")
        elif "[task=triage]" in sys_content:
            payload = TriageAgentOutput(
                status=AgentExecutionStatus.COMPLETED,
                summary="Groq triage ok",
                provider=ProviderMode.GROQ,
                model="llama-3.3-70b-versatile",
                is_simulated=False,
            ).model_dump(mode="json")
        elif "[task=sop_retrieval]" in sys_content:
            payload = SOPRetrievalAgentOutput(
                status=AgentExecutionStatus.COMPLETED,
                summary="Groq retrieval ok",
                query_used="distress_report",
                no_relevant_source=True,
                provider=ProviderMode.GROQ,
                model="llama-3.3-70b-versatile",
                is_simulated=False,
            ).model_dump(mode="json")
        elif "[task=response_planning]" in sys_content:
            payload = ResponsePlanningAgentOutput(
                status=AgentExecutionStatus.COMPLETED,
                summary="Groq planning ok",
                provider=ProviderMode.GROQ,
                model="llama-3.3-70b-versatile",
                is_simulated=False,
            ).model_dump(mode="json")
        else:
            payload = AuditAgentOutput(
                status=AgentExecutionStatus.COMPLETED,
                summary="Groq audit ok",
                provider=ProviderMode.GROQ,
                model="llama-3.3-70b-versatile",
                is_simulated=False,
            ).model_dump(mode="json")

        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(payload)}}]},
        )

    groq_settings = Settings(
        llm_provider="groq",
        groq_api_key="gsk_fake_test_key_never_real",
        groq_model="llama-3.3-70b-versatile",
    )
    groq_provider = GroqProvider(
        settings=groq_settings,
        http_client=httpx.Client(transport=httpx.MockTransport(_flaky_then_ok)),
    )
    orchestrator = PipelineOrchestrator(
        provider=groq_provider,
        db=db_session,
        max_retries=1,
    )
    ok_res = orchestrator.run_pipeline(_complete_incident())
    assert ok_res.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert ok_res.provider == ProviderMode.GROQ
    assert ok_res.is_simulated is False
    # Attempt 1 failed, attempt 2 succeeded + 4 remaining stages = 6 execution records.
    assert len(ok_res.executions) == 6
    assert ok_res.executions[0].status == AgentExecutionStatus.FAILED
    assert ok_res.executions[0].attempt_number == 1
    assert ok_res.executions[1].status == AgentExecutionStatus.COMPLETED
    assert ok_res.executions[1].attempt_number == 2

    # Persistent failure transitions workflow cleanly to PROCESSING_FAILED.
    def _always_down(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="upstream down")

    down_provider = GroqProvider(
        settings=groq_settings,
        http_client=httpx.Client(transport=httpx.MockTransport(_always_down)),
    )
    failed_res = PipelineOrchestrator(
        provider=down_provider,
        db=db_session,
        max_retries=1,
    ).run_pipeline(_complete_incident())
    assert failed_res.final_status == IncidentStatus.PROCESSING_FAILED
    assert failed_res.error_message is not None
    assert len(failed_res.executions) == 2


def test_orchestrator_enforces_human_review_gate() -> None:
    with pytest.raises(HumanReviewGateError):
        PipelineOrchestrator.assert_human_review_gate(
            IncidentStatus.FINALIZED, human_review_approved=False
        )
    with pytest.raises(HumanReviewGateError):
        PipelineOrchestrator.assert_human_review_gate(
            IncidentStatus.APPROVED_BY_REVIEWER, human_review_approved=False
        )
    PipelineOrchestrator.assert_human_review_gate(
        IncidentStatus.FINALIZED, human_review_approved=True
    )


def test_agents_api_run_synthetic_and_fetch_executions(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    payload = _complete_incident().model_dump(mode="json")

    # Reviewer and Auditor cannot trigger workflow runs.
    assert (
        client.post(
            "/api/agents/run-synthetic",
            headers=role_headers[RoleName.REVIEWER],
            json=payload,
        ).status_code
        == 403
    )

    # Non-synthetic payloads are rejected.
    non_synth = {**payload, "is_synthetic": False}
    assert (
        client.post(
            "/api/agents/run-synthetic",
            headers=role_headers[RoleName.INCIDENT_OPERATOR],
            json=non_synth,
        ).status_code
        == 400
    )

    run_res = client.post(
        "/api/agents/run-synthetic",
        headers=role_headers[RoleName.INCIDENT_OPERATOR],
        json=payload,
    )
    assert run_res.status_code == 200
    body = run_res.json()
    assert body["final_status"] == "awaiting_human_review"
    assert body["is_simulated"] is True
    assert len(body["executions"]) == 5

    trace_id = body["trace_id"]
    fetch_res = client.get(
        f"/api/agents/workflows/{trace_id}",
        headers=role_headers[RoleName.AUDITOR],
    )
    assert fetch_res.status_code == 200
    fetched = fetch_res.json()
    assert fetched["trace_id"] == trace_id
    assert len(fetched["executions"]) == 5
    assert len(fetched["outputs"]) == 5
    assert UUID(fetched["workflow_run_id"])
