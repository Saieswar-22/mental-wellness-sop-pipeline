"""Response Planning Agent: proposes SOP-grounded steps for mandatory human review."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.providers.base import LLMProvider
from app.schemas.agents import ProceduralStep, ResponsePlanningAgentOutput
from app.schemas.common import AgentExecutionStatus, AgentName
from app.schemas.pipeline import ResponsePlanningAgentInput


class ResponsePlanningAgent(
    BaseAgent[ResponsePlanningAgentInput, ResponsePlanningAgentOutput]
):
    """Prepares a proposed procedural action plan requiring human authorization."""

    agent_name = AgentName.RESPONSE_PLANNING
    output_model = ResponsePlanningAgentOutput
    system_prompt = (
        "You are the Response Planning Agent. Draft a proposed procedural response "
        "grounded strictly in the supplied published SOP passages. Clearly distinguish "
        "source-backed steps from information gaps, state assumptions and uncertainty, "
        "never diagnose or treat, and always require human review. Return JSON matching "
        "ResponsePlanningAgentOutput."
    )

    def __init__(self, provider: LLMProvider) -> None:
        super().__init__(provider)

    def run(self, agent_input: ResponsePlanningAgentInput) -> ResponsePlanningAgentOutput:
        passages = agent_input.retrieval_output.passages
        allowed_sop_ids = {p.reference.sop_id for p in passages}
        no_sources = agent_input.retrieval_output.no_relevant_source or not passages

        context = {
            "incident_category": agent_input.incident.incident_category,
            "flag_codes": [f.code for f in agent_input.triage_output.operational_flags],
            "retrieved_sop_ids": sorted(allowed_sop_ids),
            "missing_information": agent_input.intake_output.missing_information,
            "scenario": "no_sop_match"
            if no_sources
            else (agent_input.scenario_hint or ""),
        }
        prompt = (
            f"Prepare proposed procedural plan for '{agent_input.incident.synthetic_subject_alias}' "
            f"using published SOPs {sorted(allowed_sop_ids)}."
        )
        output, _ = self._invoke_provider(
            prompt,
            task_type="response_planning",
            context=context,
        )

        sanitized_steps: list[ProceduralStep] = []
        for idx, step in enumerate(output.proposed_steps, start=1):
            valid_citations = [
                sop_id for sop_id in step.citation_sop_ids if sop_id in allowed_sop_ids
            ]
            is_backed = bool(valid_citations) and not no_sources
            gap_note = step.gap_note
            if not is_backed and not gap_note:
                gap_note = (
                    "No approved published SOP passage available to back this step; "
                    "human reviewer confirmation required."
                )
            sanitized_steps.append(
                ProceduralStep(
                    step_number=idx,
                    action=step.action,
                    responsible_role=step.responsible_role,
                    is_source_backed=is_backed,
                    citation_sop_ids=valid_citations,
                    gap_note=gap_note,
                )
            )

        if not sanitized_steps:
            sanitized_steps.append(
                ProceduralStep(
                    step_number=1,
                    action=(
                        "Escalate incident record to an authorized Reviewer with all "
                        "intake details and operational flags."
                    ),
                    responsible_role="Incident Operator",
                    is_source_backed=bool(allowed_sop_ids),
                    citation_sop_ids=sorted(allowed_sop_ids)[:1],
                    gap_note=(
                        None
                        if allowed_sop_ids
                        else "No matching published SOP content retrieved."
                    ),
                )
            )

        info_gaps = list(
            dict.fromkeys(
                [
                    *agent_input.intake_output.missing_information,
                    *agent_input.intake_output.contradictory_fields,
                    *output.information_gaps,
                    *(
                        ["No published SOP passages retrieved to ground response plan."]
                        if no_sources
                        else []
                    ),
                ]
            )
        )

        uncertainty = list(
            dict.fromkeys(
                [
                    *agent_input.triage_output.uncertainty_reasons,
                    *output.uncertainty_notes,
                    "Proposed procedural plan only; cannot be executed or finalized without Reviewer approval.",
                ]
            )
        )

        return output.model_copy(
            update={
                "status": AgentExecutionStatus.COMPLETED,
                "requires_human_review": True,
                "proposed_steps": sanitized_steps,
                "source_references": [p.reference for p in passages],
                "information_gaps": info_gaps,
                "uncertainty_notes": uncertainty,
            }
        )
