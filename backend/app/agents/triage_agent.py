"""Triage Agent: applies versioned non-clinical operational rubric (rubric-v1)."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.agents.rubric import (
    NON_CLINICAL_RUBRIC_DISCLAIMER,
    RUBRIC_VERSION,
    evaluate_operational_rubric,
)
from app.providers.base import LLMProvider
from app.schemas.agents import TriageAgentOutput
from app.schemas.common import AgentExecutionStatus, AgentName
from app.schemas.pipeline import TriageAgentInput


class TriageAgent(BaseAgent[TriageAgentInput, TriageAgentOutput]):
    """Evaluates administrative urgency indicators using rubric-v1."""

    agent_name = AgentName.TRIAGE
    output_model = TriageAgentOutput
    system_prompt = (
        "You are the Triage Agent in a non-clinical operational workflow. "
        "Apply only the documented non-clinical rubric (rubric-v1). Never diagnose "
        "any condition, never compute a clinical risk score, and never claim a person "
        "is safe or unsafe. Explain which supplied facts triggered each operational flag. "
        "Return JSON matching TriageAgentOutput."
    )

    def __init__(self, provider: LLMProvider) -> None:
        super().__init__(provider)

    def run(self, agent_input: TriageAgentInput) -> TriageAgentOutput:
        flags, uncertainty_reasons = evaluate_operational_rubric(
            agent_input.incident, agent_input.intake_output
        )
        context = {
            "rubric_version": RUBRIC_VERSION,
            "immediate_safety_concern_reported": (
                agent_input.incident.immediate_safety_concern_reported
            ),
            "incident_category": agent_input.incident.incident_category,
            "missing_information": agent_input.intake_output.missing_information,
            "contradictory_fields": agent_input.intake_output.contradictory_fields,
            "scenario": agent_input.scenario_hint or "",
        }
        prompt = (
            f"Evaluate non-clinical operational rubric {RUBRIC_VERSION} for "
            f"category='{agent_input.incident.incident_category}' with "
            f"{len(flags)} deterministic flag(s)."
        )
        output, llm_resp = self._invoke_provider(
            prompt,
            task_type="triage",
            context=context,
        )

        if llm_resp.is_simulated:
            uncertainty_reasons.append(
                "Generated under simulated mock mode; confirm flags during human review."
            )

        deduped_uncertainty = list(dict.fromkeys([*uncertainty_reasons, *output.uncertainty_reasons]))

        return output.model_copy(
            update={
                "status": AgentExecutionStatus.COMPLETED,
                "rubric_version": RUBRIC_VERSION,
                "operational_flags": flags,
                "uncertainty_reasons": deduped_uncertainty,
                "non_clinical_disclaimer": NON_CLINICAL_RUBRIC_DISCLAIMER,
                "missing_information": agent_input.intake_output.missing_information,
                "requires_human_review": True,
            }
        )
