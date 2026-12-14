"""Triage Agent: hybrid non-clinical operational rubric and concern assessment."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.agents.rubric import (
    CONCERN_ASSESSMENT_VERSION,
    NON_CLINICAL_RUBRIC_DISCLAIMER,
    RUBRIC_VERSION,
    detect_explicit_escalation,
    enforce_assessment_guardrails,
    evaluate_deterministic_concern_assessment,
    evaluate_operational_rubric,
)
from app.providers.base import LLMProvider
from app.schemas.agents import TriageAgentOutput
from app.schemas.common import AgentExecutionStatus, AgentName
from app.schemas.pipeline import TriageAgentInput


class TriageAgent(BaseAgent[TriageAgentInput, TriageAgentOutput]):
    """Evaluates administrative urgency indicators and non-clinical routing levels."""

    agent_name = AgentName.TRIAGE
    output_model = TriageAgentOutput
    system_prompt = (
        "You are the Triage & Concern Assessment Agent in a non-clinical operational workflow. "
        "Examine the supplied incident narrative, extracted operational indicators, deterministic "
        "rubric rules (rubric-v1 and concern-assessment-v1), and retrieved published SOP passages "
        "to generate a provisional Level 1, 2, 3, or 4 ConcernAssessment with an explanation and "
        "recommended support-routing action. Never assign a psychiatric diagnosis, never calculate "
        "a clinical risk score, never declare that a person is safe, never say Level 3 means no "
        "human is needed, do not invent facts, deadlines, phone numbers, emergency dispatch "
        "procedures, or unretrieved SOP citations, never combine a coordinator timeframe with "
        "emergency services dispatch, and never downgrade explicit escalation rules. Return JSON "
        "matching TriageAgentOutput including concern_assessment."
    )

    def __init__(self, provider: LLMProvider) -> None:
        super().__init__(provider)

    def run(self, agent_input: TriageAgentInput) -> TriageAgentOutput:
        passages = list(agent_input.retrieved_passages)
        verified_refs = [p.reference for p in passages]
        allowed_sop_ids = {ref.sop_id for ref in verified_refs}

        flags, uncertainty_reasons = evaluate_operational_rubric(
            agent_input.incident, agent_input.intake_output
        )
        deterministic_assessment = evaluate_deterministic_concern_assessment(
            agent_input.incident, agent_input.intake_output
        )
        escalation_triggered, escalation_facts = detect_explicit_escalation(
            agent_input.incident
        )
        triggering_facts = [
            fact for flag in flags for fact in flag.triggering_facts
        ]
        safe_missing = [
            f
            for f in agent_input.intake_output.missing_information
            if not (escalation_triggered and f == "immediate_safety_concern_reported")
        ]
        retrieved_sop_passages = [
            {
                "sop_id": p.reference.sop_id,
                "sop_title": p.reference.sop_title,
                "version_number": p.reference.version_number,
                "section_number": p.reference.section_number,
                "section_title": p.reference.section_title,
                "chunk_id": p.reference.chunk_id,
                "content": p.content[:550],
            }
            for p in passages
        ]
        context = {
            "rubric_version": RUBRIC_VERSION,
            "assessment_version": CONCERN_ASSESSMENT_VERSION,
            "immediate_safety_concern_reported": (
                agent_input.incident.immediate_safety_concern_reported
            ),
            "escalation_triggered": escalation_triggered,
            "escalation_facts": escalation_facts,
            "triggering_facts": triggering_facts,
            "title": agent_input.incident.title,
            "incident_category": agent_input.incident.incident_category,
            "reported_at_text": agent_input.incident.reported_at_text or "",
            "location_context": agent_input.incident.location_context or "",
            "support_requested": agent_input.incident.support_requested or "",
            "narrative_summary": agent_input.incident.narrative_summary,
            "additional_context": agent_input.incident.additional_context or "",
            "missing_information": safe_missing,
            "optional_missing_fields": agent_input.intake_output.optional_missing_fields,
            "contradictory_fields": agent_input.intake_output.contradictory_fields,
            "operational_indicators": deterministic_assessment.operational_indicators,
            "retrieved_sop_ids": sorted(allowed_sop_ids),
            "retrieved_sop_passages": retrieved_sop_passages,
            "deterministic_urgency_level": deterministic_assessment.urgency_level,
            "deterministic_routing_action": deterministic_assessment.recommended_routing_action,
            "deterministic_rationale": deterministic_assessment.recommendation_rationale,
            "deterministic_uncertainty": deterministic_assessment.uncertainty_explanation,
            "deterministic_flag_codes": [f.code for f in flags],
            "deterministic_flags": [f.model_dump(mode="json") for f in flags],
            "scenario": agent_input.scenario_hint or "",
        }
        prompt = (
            f"Assess incident '{agent_input.incident.title}' "
            f"(category='{agent_input.incident.incident_category}') under {RUBRIC_VERSION} and "
            f"{CONCERN_ASSESSMENT_VERSION} with {len(flags)} deterministic flag(s), baseline tier "
            f"'{deterministic_assessment.urgency_label}', and {len(retrieved_sop_passages)} "
            f"retrieved published SOP passage(s)."
        )
        output, llm_resp = self._invoke_provider(
            prompt,
            task_type="triage",
            context=context,
        )

        dropped_unverified: list[str] = []
        if output.concern_assessment is not None and output.concern_assessment.sop_citations:
            dropped_unverified = sorted(
                {
                    ref.sop_id
                    for ref in output.concern_assessment.sop_citations
                    if ref.sop_id not in allowed_sop_ids
                }
            )

        validated_assessment = enforce_assessment_guardrails(
            deterministic_assessment,
            output.concern_assessment,
            is_simulated=llm_resp.is_simulated,
            retrieved_passages=passages,
        )

        if llm_resp.is_simulated:
            uncertainty_reasons.append(
                "Generated under simulated mock mode; confirm flags and routing assessment during human review."
            )

        warnings = list(output.warnings)
        if dropped_unverified:
            warnings.append(
                f"Removed unverified SOP reference(s) from model assessment: {', '.join(dropped_unverified)}."
            )
        if validated_assessment.unsupported_claims_flagged:
            warnings.extend(validated_assessment.unsupported_claims_flagged)

        deduped_uncertainty = list(
            dict.fromkeys([*uncertainty_reasons, *output.uncertainty_reasons])
        )

        return output.model_copy(
            update={
                "status": AgentExecutionStatus.COMPLETED,
                "rubric_version": RUBRIC_VERSION,
                "operational_flags": flags,
                "source_references": verified_refs,
                "uncertainty_reasons": deduped_uncertainty,
                "warnings": list(dict.fromkeys(warnings)),
                "non_clinical_disclaimer": NON_CLINICAL_RUBRIC_DISCLAIMER,
                "missing_information": safe_missing,
                "requires_human_review": True,
                "concern_assessment": validated_assessment,
            }
        )
