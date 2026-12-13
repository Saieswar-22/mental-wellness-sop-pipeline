"""Unit tests for Phase 0 Pydantic schemas."""

from __future__ import annotations

import unittest

from pydantic import ValidationError

from app.schemas.agents import (
    AuditAgentOutput,
    IntakeAgentOutput,
    OperationalFlag,
    ProceduralStep,
    ResponsePlanningAgentOutput,
    RetrievedPassage,
    SOPRetrievalAgentOutput,
    TriageAgentOutput,
)
from app.schemas.common import (
    AgentExecutionStatus,
    AgentName,
    ProviderMode,
    ReviewDecision,
    SourceReference,
)
from app.schemas.incident import IncidentCreate
from app.schemas.review import HumanReviewCreate
from app.schemas.sop import STANDARD_SOP_SECTIONS, SOPCreate


class SchemaValidationTests(unittest.TestCase):
    """Validate structured agent, incident, SOP, and review schemas."""

    def test_five_agent_output_schemas(self) -> None:
        intake = IntakeAgentOutput(
            status=AgentExecutionStatus.COMPLETED,
            summary="Synthetic intake normalized.",
            normalized_fields={"reporter_role": "staff_advisor"},
            provider=ProviderMode.MOCK,
            model="deterministic-v1",
            is_simulated=True,
        )
        self.assertEqual(intake.agent_name, AgentName.INTAKE)

        triage = TriageAgentOutput(
            status=AgentExecutionStatus.COMPLETED,
            summary="Operational rubric evaluated.",
            operational_flags=[
                OperationalFlag(
                    code="OP-TIME-01",
                    label="Same-day coordinator follow-up",
                    urgency_level="elevated",
                    triggering_facts=["synthetic_flag=reported_distress"],
                    rationale="Matches documented non-clinical escalation criterion.",
                )
            ],
            provider=ProviderMode.MOCK,
            model="deterministic-v1",
            is_simulated=True,
        )
        self.assertEqual(triage.rubric_version, "rubric-v1")

        ref = SourceReference(
            sop_id="MW-001",
            sop_title="Incident Intake and Registration",
            version_number="1.0",
            section_number="7",
            section_title="Procedure / Workflow",
            page_number=2,
            chunk_id="mw-001-v1-sec7-c1",
        )
        retrieval = SOPRetrievalAgentOutput(
            status=AgentExecutionStatus.COMPLETED,
            summary="Retrieved 1 published SOP passage.",
            query_used="incident intake registration steps",
            passages=[
                RetrievedPassage(
                    reference=ref,
                    content="Log the operational incident using synthetic/authorized fields.",
                )
            ],
            source_references=[ref],
            provider=ProviderMode.MOCK,
            model="deterministic-v1",
            is_simulated=True,
        )
        self.assertFalse(retrieval.no_relevant_source)

        plan = ResponsePlanningAgentOutput(
            status=AgentExecutionStatus.COMPLETED,
            summary="Proposed procedural plan ready for human review.",
            proposed_steps=[
                ProceduralStep(
                    step_number=1,
                    action="Confirm intake completeness and notify designated coordinator.",
                    responsible_role="Incident Operator",
                    is_source_backed=True,
                    citation_sop_ids=["MW-001"],
                )
            ],
            source_references=[ref],
            provider=ProviderMode.MOCK,
            model="deterministic-v1",
            is_simulated=True,
        )
        self.assertTrue(plan.requires_human_review)

        audit = AuditAgentOutput(
            status=AgentExecutionStatus.COMPLETED,
            summary="Workflow checks verified.",
            workflow_complete=True,
            citations_verified=True,
            only_published_sops_used=True,
            human_review_verified=False,
            checks_passed=["intake_present", "published_sop_citation"],
            provider=ProviderMode.MOCK,
            model="deterministic-v1",
            is_simulated=True,
        )
        self.assertEqual(audit.agent_name, AgentName.AUDIT)

    def test_response_planning_cannot_disable_human_review(self) -> None:
        with self.assertRaises(ValidationError):
            ResponsePlanningAgentOutput(
                status=AgentExecutionStatus.COMPLETED,
                summary="Attempt bypass",
                requires_human_review=False,  # type: ignore[arg-type]
                provider=ProviderMode.MOCK,
                model="deterministic-v1",
            )

    def test_sop_standard_sections_and_code_pattern(self) -> None:
        self.assertEqual(len(STANDARD_SOP_SECTIONS), 14)
        valid = SOPCreate(
            sop_code="MW-001",
            title="Incident Intake and Registration",
            owner_department="Student Support Operations",
        )
        self.assertEqual(valid.sop_code, "MW-001")
        with self.assertRaises(ValidationError):
            SOPCreate(
                sop_code="bad-code",
                title="Invalid Code",
                owner_department="Operations",
            )

    def test_incident_and_review_validation(self) -> None:
        incident = IncidentCreate(
            title="Synthetic Distress Report Demo",
            incident_category="distress_report",
            reporter_role="Staff Member",
            synthetic_subject_alias="SYNTH-CASE-001",
            narrative_summary="Synthetic narrative describing a reported concern for workflow testing.",
            is_synthetic=True,
        )
        self.assertTrue(incident.is_synthetic)

        review = HumanReviewCreate(
            decision=ReviewDecision.APPROVE,
            rationale="Procedural steps align with MW-001 published guidance.",
        )
        self.assertEqual(review.decision, ReviewDecision.APPROVE)
        with self.assertRaises(ValidationError):
            HumanReviewCreate(decision=ReviewDecision.REJECT, rationale="no")


if __name__ == "__main__":
    unittest.main()
