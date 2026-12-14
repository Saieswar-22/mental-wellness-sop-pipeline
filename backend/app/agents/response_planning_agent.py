"""Response Planning Agent: proposes SOP-grounded steps for mandatory human review."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.agents.rubric import verify_text_against_sop_passages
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
        "grounded strictly in the supplied published SOP passages. When retrieved_sop_passages is "
        "non-empty, output ONLY operational steps directly derived from those passages, with "
        "is_source_backed=true and exact matching SOP code(s) from retrieved_sop_ids in citation_sop_ids "
        "(e.g., [\"MW-002\", \"MW-003\"]); do NOT append extra un-cited meta-steps about internal "
        "Human Reviewer policy since mandatory human review is enforced separately via requires_human_review=true. "
        "When contradictions or blocking gaps exist (Level 4 / Needs Information), restrict steps to "
        "clarification/hold actions per retrieved SOPs (e.g., MW-007) rather than suggesting Finalize or Close. "
        "Assign responsible_role exclusively to an authorized human operational role (such as 'Duty Coordinator', "
        "'Incident Operator', 'Program Coordinator', or 'Human Reviewer')—never 'AI assistant'. "
        "Do NOT invent deadlines, response times, phone numbers, emergency dispatch directives, or "
        "ungrounded escalation rules not explicitly stated in the cited SOP passage. Only mark a step "
        "is_source_backed=false with citation_sop_ids=[] and an explicit gap_note when no retrieved SOP passage covers it. "
        "Never diagnose or treat, and always require human review. Return JSON matching ResponsePlanningAgentOutput."
    )

    def __init__(self, provider: LLMProvider) -> None:
        super().__init__(provider)

    def run(self, agent_input: ResponsePlanningAgentInput) -> ResponsePlanningAgentOutput:
        passages = agent_input.retrieval_output.passages
        allowed_sop_ids = {p.reference.sop_id for p in passages}
        no_sources = agent_input.retrieval_output.no_relevant_source or not passages
        triage_assessment = agent_input.triage_output.concern_assessment
        escalation_required = bool(
            (triage_assessment and triage_assessment.escalation_required)
            or any(f.code == "OP-URG-01" for f in agent_input.triage_output.operational_flags)
        )
        safe_missing = [
            f
            for f in agent_input.intake_output.missing_information
            if not (escalation_required and f == "immediate_safety_concern_reported")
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
            "title": agent_input.incident.title,
            "incident_category": agent_input.incident.incident_category,
            "narrative_summary": agent_input.incident.narrative_summary,
            "support_requested": agent_input.incident.support_requested or "",
            "additional_context": agent_input.incident.additional_context or "",
            "flag_codes": [f.code for f in agent_input.triage_output.operational_flags],
            "operational_indicators": (
                triage_assessment.operational_indicators if triage_assessment else []
            ),
            "recommended_routing_action": (
                triage_assessment.recommended_routing_action if triage_assessment else ""
            ),
            "recommendation_rationale": (
                triage_assessment.recommendation_rationale if triage_assessment else ""
            ),
            "retrieved_sop_ids": sorted(allowed_sop_ids),
            "retrieved_sop_passages": retrieved_sop_passages,
            "missing_information": safe_missing,
            "contradictory_fields": agent_input.intake_output.contradictory_fields,
            "escalation_required": escalation_required,
            "urgency_level": (
                triage_assessment.urgency_level if triage_assessment else None
            ),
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

        passage_by_sop: dict[str, list] = {}
        for p in passages:
            passage_by_sop.setdefault(p.reference.sop_id, []).append(p)

        flagged_claim_warnings: list[str] = []
        sanitized_steps: list[ProceduralStep] = []
        for idx, step in enumerate(output.proposed_steps, start=1):
            role = (step.responsible_role or "Incident Operator").strip()
            if not role or role.lower() in ("ai", "ai assistant", "assistant", "llm", "model"):
                role = "Duty Coordinator" if escalation_required else "Incident Operator"
                flagged_claim_warnings.append(
                    f"Step {idx} assigned an AI/non-human role ('{step.responsible_role}'); reassigned to authorized human role '{role}'."
                )
            valid_citations = [
                sop_id for sop_id in step.citation_sop_ids if sop_id in allowed_sop_ids
            ]
            cited_passages = [
                p for sop_id in valid_citations for p in passage_by_sop.get(sop_id, [])
            ]
            step_claim_flags = verify_text_against_sop_passages(
                step.action,
                cited_passages if cited_passages else passages,
            )
            is_backed = (
                bool(valid_citations)
                and not no_sources
                and not step_claim_flags
            )
            gap_note = step.gap_note
            if step_claim_flags:
                flag_summary = "; ".join(step_claim_flags)
                gap_note = (
                    f"Flagged unsupported instruction lacking published SOP evidence ({flag_summary}). "
                    "Human Reviewer confirmation required before execution."
                )
                valid_citations = []
                flagged_claim_warnings.append(
                    f"Step {idx} flagged as unsupported by cited SOP text: {flag_summary}"
                )
            elif not is_backed and not gap_note:
                gap_note = (
                    "No approved published SOP passage available to back this step; "
                    "human reviewer confirmation required."
                )
            sanitized_steps.append(
                ProceduralStep(
                    step_number=idx,
                    action=step.action,
                    responsible_role=role,
                    is_source_backed=is_backed,
                    citation_sop_ids=valid_citations,
                    gap_note=gap_note,
                )
            )

        if not no_sources and any(s.is_source_backed for s in sanitized_steps):
            # Drop redundant un-cited internal review/closure meta-steps when grounded SOP steps exist
            # (mandatory human review is enforced via requires_human_review=True; unsafe flagged claims stay visible).
            filtered_steps: list[ProceduralStep] = []
            for st in sanitized_steps:
                is_flagged = bool(st.gap_note and "Flagged unsupported instruction" in st.gap_note)
                is_redundant_review_meta = (
                    not st.is_source_backed
                    and not is_flagged
                    and (
                        "human reviewer" in st.action.lower()
                        or "internal review polic" in (st.gap_note or "").lower()
                    )
                )
                if not is_redundant_review_meta:
                    filtered_steps.append(st)
            if filtered_steps:
                sanitized_steps = [
                    st.model_copy(update={"step_number": i})
                    for i, st in enumerate(filtered_steps, start=1)
                ]
        if not sanitized_steps:
            sanitized_steps.append(
                ProceduralStep(
                    step_number=1,
                    action=(
                        "Escalate incident record immediately to authorized human duty coordinator and Reviewer."
                        if escalation_required
                        else "Escalate incident record to an authorized Reviewer with all intake details and operational flags."
                    ),
                    responsible_role="Duty Coordinator" if escalation_required else "Incident Operator",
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
                    *safe_missing,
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
                    *(
                        [
                            "Explicit immediate escalation indicator active: Level 1 human attention takes precedence without delaying behind missing optional context."
                        ]
                        if escalation_required
                        else []
                    ),
                    *(
                        [
                            f"Preserved intake contradiction(s) requiring human verification without automated resolution: {'; '.join(agent_input.intake_output.contradictory_fields)}"
                        ]
                        if agent_input.intake_output.contradictory_fields
                        else []
                    ),
                    *output.uncertainty_notes,
                    "Proposed procedural plan only; cannot be executed or finalized without Reviewer approval.",
                ]
            )
        )

        summary_text = output.summary
        summary_flags = verify_text_against_sop_passages(summary_text, passages)
        if summary_flags:
            flagged_claim_warnings.extend(
                [f"Response plan summary flagged: {flag}" for flag in summary_flags]
            )
            cited_summary = ", ".join(sorted(allowed_sop_ids)) or "none"
            summary_text = (
                f"Proposed procedural response plan for {agent_input.incident.synthetic_subject_alias} "
                f"(retrieved SOPs: {cited_summary}; mandatory Reviewer approval required). "
                "Unverified model claims in summary were flagged for human Reviewer verification."
            )

        findings = list(output.findings)
        if escalation_required:
            findings = list(
                dict.fromkeys(
                    [
                        *findings,
                        "Explicit immediate escalation indicator preserved (LEVEL 1 coordination required).",
                    ]
                )
            )

        return output.model_copy(
            update={
                "status": AgentExecutionStatus.COMPLETED,
                "summary": summary_text,
                "requires_human_review": True,
                "findings": findings,
                "warnings": list(dict.fromkeys([*output.warnings, *flagged_claim_warnings])),
                "proposed_steps": sanitized_steps,
                "source_references": [p.reference for p in passages],
                "information_gaps": info_gaps,
                "uncertainty_notes": list(
                    dict.fromkeys([*uncertainty, *flagged_claim_warnings])
                ),
            }
        )
