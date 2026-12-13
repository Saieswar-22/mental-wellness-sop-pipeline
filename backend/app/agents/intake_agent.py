"""Intake Agent: normalizes supplied fields and detects missing/contradictory info."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.providers.base import LLMProvider
from app.schemas.agents import IntakeAgentOutput
from app.schemas.common import AgentExecutionStatus, AgentName
from app.schemas.incident import IncidentCreate
from app.schemas.pipeline import IntakeAgentInput


class IntakeAgent(BaseAgent[IntakeAgentInput, IntakeAgentOutput]):
    """Structures supplied incident information without inferring unstated facts."""

    agent_name = AgentName.INTAKE
    output_model = IntakeAgentOutput
    system_prompt = (
        "You are the Intake Agent in a non-clinical procedural SOP pipeline. "
        "Normalize only explicitly supplied fields, identify missing or contradictory "
        "operational details, and never infer unstated facts or diagnose conditions. "
        "Return JSON matching IntakeAgentOutput."
    )

    def __init__(self, provider: LLMProvider) -> None:
        super().__init__(provider)

    def run(self, agent_input: IntakeAgentInput) -> IntakeAgentOutput:
        incident = agent_input.incident
        normalized = self._normalize_supplied_fields(incident)
        missing, questions = self._detect_missing_fields(incident)
        contradictions, contradiction_questions = self._detect_contradictions(incident)
        questions.extend(contradiction_questions)

        context = {
            **normalized,
            "scenario": agent_input.scenario_hint or "",
        }
        prompt = (
            f"Normalize intake record '{incident.synthetic_subject_alias}' "
            f"(category={incident.incident_category}, gap_count={len(missing)}, "
            f"contradiction_count={len(contradictions)})."
        )
        output, _ = self._invoke_provider(
            prompt,
            task_type="intake",
            context=context,
        )

        merged_missing = _dedupe([*missing, *output.missing_information])
        merged_contradictions = _dedupe([*contradictions, *output.contradictory_fields])
        merged_questions = _dedupe([*questions, *output.clarification_questions])
        needs_input = bool(merged_missing or merged_contradictions)

        return output.model_copy(
            update={
                "status": (
                    AgentExecutionStatus.NEEDS_INPUT
                    if needs_input
                    else AgentExecutionStatus.COMPLETED
                ),
                "normalized_fields": normalized,
                "missing_information": merged_missing,
                "contradictory_fields": merged_contradictions,
                "clarification_questions": merged_questions,
                "warnings": _dedupe([*output.warnings, *merged_contradictions]),
                "requires_human_review": needs_input or output.requires_human_review,
            }
        )

    @staticmethod
    def _normalize_supplied_fields(incident: IncidentCreate) -> dict[str, str]:
        fields: dict[str, str] = {
            "title": incident.title.strip(),
            "incident_category": incident.incident_category.strip().lower(),
            "reporter_role": incident.reporter_role.strip(),
            "synthetic_subject_alias": incident.synthetic_subject_alias.strip(),
            "narrative_summary": incident.narrative_summary.strip(),
            "is_synthetic": str(incident.is_synthetic),
        }
        if incident.reported_at_text and incident.reported_at_text.strip():
            fields["reported_at_text"] = incident.reported_at_text.strip()
        if incident.location_context and incident.location_context.strip():
            fields["location_context"] = incident.location_context.strip()
        if incident.immediate_safety_concern_reported is not None:
            fields["immediate_safety_concern_reported"] = str(
                incident.immediate_safety_concern_reported
            )
        if incident.support_requested and incident.support_requested.strip():
            fields["support_requested"] = incident.support_requested.strip()
        if incident.additional_context and incident.additional_context.strip():
            fields["additional_context"] = incident.additional_context.strip()
        return fields

    @staticmethod
    def _detect_missing_fields(incident: IncidentCreate) -> tuple[list[str], list[str]]:
        missing: list[str] = []
        questions: list[str] = []
        if not incident.reported_at_text or not incident.reported_at_text.strip():
            missing.append("reported_at_text")
            questions.append("When was the concern observed or reported?")
        if not incident.location_context or not incident.location_context.strip():
            missing.append("location_context")
            questions.append("What is the operational location or setting context?")
        if incident.immediate_safety_concern_reported is None:
            missing.append("immediate_safety_concern_reported")
            questions.append(
                "Did the reporter indicate an immediate operational safety concern (yes/no)?"
            )
        if not incident.support_requested or not incident.support_requested.strip():
            missing.append("support_requested")
            questions.append("What procedural support or coordination was requested?")
        return missing, questions

    @staticmethod
    def _detect_contradictions(incident: IncidentCreate) -> tuple[list[str], list[str]]:
        contradictions: list[str] = []
        questions: list[str] = []
        narrative = incident.narrative_summary.lower()

        if incident.immediate_safety_concern_reported is False and any(
            phrase in narrative
            for phrase in (
                "immediate emergency",
                "immediate safety concern",
                "urgent emergency response",
                "called emergency services",
            )
        ):
            contradictions.append(
                "immediate_safety_concern_reported=False conflicts with immediate-concern wording in narrative_summary."
            )
            questions.append(
                "Clarify whether immediate procedural escalation is required given the narrative description."
            )
        elif incident.immediate_safety_concern_reported is True and any(
            phrase in narrative
            for phrase in ("no immediate safety concern", "non-urgent routine inquiry")
        ):
            contradictions.append(
                "immediate_safety_concern_reported=True conflicts with non-urgent wording in narrative_summary."
            )
            questions.append(
                "Clarify whether an immediate safety concern was actually reported."
            )
        return contradictions, questions


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        clean = item.strip()
        if clean and clean not in seen:
            seen.add(clean)
            result.append(clean)
    return result
