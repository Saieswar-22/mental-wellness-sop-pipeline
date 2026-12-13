"""Audit Agent: verifies workflow completeness, citations, and human review gate."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.providers.base import LLMProvider
from app.schemas.agents import AuditAgentOutput
from app.schemas.common import AgentExecutionStatus, AgentName
from app.schemas.pipeline import AuditAgentInput


class AuditAgent(BaseAgent[AuditAgentInput, AuditAgentOutput]):
    """Audits pipeline outputs, SOP citation validity, and human review gate state."""

    agent_name = AgentName.AUDIT
    output_model = AuditAgentOutput
    system_prompt = (
        "You are the Audit Agent. Verify workflow completeness, published SOP citation "
        "grounding, and human review gate compliance. Return JSON matching AuditAgentOutput."
    )

    def __init__(self, provider: LLMProvider) -> None:
        super().__init__(provider)

    def run(self, agent_input: AuditAgentInput) -> AuditAgentOutput:
        checks_passed: list[str] = []
        checks_failed: list[str] = []

        if agent_input.intake_output is not None:
            checks_passed.append("intake_stage_executed")
        else:
            checks_failed.append("intake_stage_missing")

        if (
            agent_input.triage_output is not None
            and agent_input.triage_output.rubric_version == "rubric-v1"
        ):
            checks_passed.append("non_clinical_rubric_v1_applied")
        else:
            checks_failed.append("triage_rubric_missing")

        if agent_input.retrieval_output is not None:
            checks_passed.append("sop_retrieval_executed")
        else:
            checks_failed.append("sop_retrieval_missing")

        if (
            agent_input.planning_output is not None
            and agent_input.planning_output.requires_human_review is True
        ):
            checks_passed.append("response_planning_requires_human_review")
        else:
            checks_failed.append("response_planning_missing_or_gate_disabled")

        retrieved_ids = (
            {p.reference.sop_id for p in agent_input.retrieval_output.passages}
            if agent_input.retrieval_output is not None
            else set()
        )
        cited_ids: set[str] = set()
        if agent_input.planning_output is not None:
            for step in agent_input.planning_output.proposed_steps:
                cited_ids.update(step.citation_sop_ids)
            for ref in agent_input.planning_output.source_references:
                cited_ids.add(ref.sop_id)

        unverified_citations = cited_ids - retrieved_ids
        citations_verified = len(unverified_citations) == 0
        if citations_verified:
            checks_passed.append("all_citations_traceable_to_retrieval")
        else:
            checks_failed.append(
                f"unverified_citations:{','.join(sorted(unverified_citations))}"
            )

        only_published = True
        if agent_input.retrieval_output is not None:
            for passage in agent_input.retrieval_output.passages:
                ver_lower = passage.reference.version_number.lower()
                if "draft" in ver_lower or "archived" in ver_lower:
                    only_published = False
        if agent_input.published_sop_ids is not None and cited_ids:
            if not cited_ids.issubset(agent_input.published_sop_ids):
                only_published = False

        if only_published:
            checks_passed.append("only_published_sops_used")
        else:
            checks_failed.append("non_published_sop_referenced")

        human_review_verified = bool(agent_input.human_review_approved)
        if human_review_verified:
            checks_passed.append("human_review_approved")
        else:
            checks_passed.append("awaiting_mandatory_human_review")

        workflow_complete = len(checks_failed) == 0

        context = {
            "workflow_status": agent_input.workflow_status.value,
            "human_review_verified": human_review_verified,
            "citations_verified": citations_verified,
            "only_published_sops_used": only_published,
            "scenario": agent_input.scenario_hint or "",
        }
        prompt = (
            f"Audit pipeline state '{agent_input.workflow_status.value}': "
            f"passed={len(checks_passed)}, failed={len(checks_failed)}."
        )
        output, _ = self._invoke_provider(
            prompt,
            task_type="audit",
            context=context,
        )

        return output.model_copy(
            update={
                "status": AgentExecutionStatus.COMPLETED,
                "workflow_complete": workflow_complete,
                "citations_verified": citations_verified,
                "only_published_sops_used": only_published,
                "human_review_verified": human_review_verified,
                "checks_passed": checks_passed,
                "checks_failed": checks_failed,
                "source_references": (
                    list(agent_input.retrieval_output.source_references)
                    if agent_input.retrieval_output is not None
                    else []
                ),
                "requires_human_review": not human_review_verified,
            }
        )
