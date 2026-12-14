"""Intake Agent: normalizes supplied fields and detects missing/contradictory info."""

from __future__ import annotations

import re

from app.agents.base import BaseAgent
from app.agents.rubric import (
    EXPLICIT_ESCALATION_POLICY_MARKERS,
    detect_explicit_escalation,
    has_positive_indicator,
)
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
        "Normalize only explicitly supplied fields, distinguish mandatory vs optional "
        "information gaps without claiming a confirmed trigger is missing, identify "
        "contradictory statements without resolving them automatically, and preserve "
        "explicit escalation indicators. Return JSON matching IntakeAgentOutput."
    )

    _INCOMPLETE_NARRATIVE_PATTERNS: tuple[str, ...] = (
        r"\bwithout\s+time\s+or\s+location\b",
        r"\bmissing\s+time\s+and\s+location\b",
        r"\bbefore\s+giving\s+(?:time|location|safety|support)\b",
        r"\b(?:details|information|context)\s+(?:are\s+|were\s+)?(?:missing|unknown|unavailable|incomplete|pending|not\s+yet\s+(?:provided|supplied))\b",
        r"\bno\s+(?:additional\s+)?(?:details|context)\s+(?:were\s+|are\s+)?(?:provided|given|available|supplied)\b",
        r"\bno\s+(?:time|location)\s+(?:or\s+(?:location|time)\s+)?(?:provided|given|reported|available)\b",
        r"\b(?:tbd|to\s+be\s+(?:determined|confirmed)|pending\s+(?:details|clarification|information)|unclear\s+what\s+happened)\b",
    )

    def __init__(self, provider: LLMProvider) -> None:
        super().__init__(provider)

    def run(self, agent_input: IntakeAgentInput) -> IntakeAgentOutput:
        incident = agent_input.incident
        normalized = self._normalize_supplied_fields(incident)
        escalation_triggered, escalation_facts = detect_explicit_escalation(incident)
        missing, optional_missing, questions = self._detect_missing_fields(
            incident, escalation_triggered=escalation_triggered
        )
        contradictions, contradiction_questions = self._detect_contradictions(incident)
        questions.extend(contradiction_questions)

        context = {
            **normalized,
            "escalation_triggered": escalation_triggered,
            "escalation_facts": escalation_facts,
            "missing_information": missing,
            "optional_missing_fields": optional_missing,
            "contradictory_fields": contradictions,
            "scenario": agent_input.scenario_hint or "",
        }
        prompt = (
            f"Normalize intake record '{incident.synthetic_subject_alias}' "
            f"(category={incident.incident_category}, blocking_gaps={len(missing)}, "
            f"optional_omitted={len(optional_missing)}, contradictions={len(contradictions)})."
        )
        output, _ = self._invoke_provider(
            prompt,
            task_type="intake",
            context=context,
        )

        # Rule 5: Never classify a confirmed field or confirmed escalation status as missing.
        confirmed_keys = set(normalized.keys())
        if escalation_triggered:
            confirmed_keys.add("immediate_safety_concern_reported")

        merged_missing = [
            item
            for item in _dedupe([*missing, *output.missing_information])
            if item not in confirmed_keys
        ]
        merged_optional_missing = [
            item
            for item in _dedupe([*optional_missing, *output.optional_missing_fields])
            if item not in confirmed_keys and item not in merged_missing
        ]
        merged_contradictions = _dedupe([*contradictions, *output.contradictory_fields])
        merged_questions = _dedupe([*questions, *output.clarification_questions])
        needs_input = bool(merged_missing or merged_contradictions)

        findings = list(output.findings)
        if escalation_triggered:
            findings = _dedupe(
                [
                    *findings,
                    f"Explicit immediate escalation indicator preserved ({', '.join(escalation_facts)}).",
                ]
            )
        if merged_optional_missing and not merged_missing:
            findings = _dedupe(
                [
                    *findings,
                    f"Mandatory operational context sufficient; optional fields omitted: {', '.join(merged_optional_missing)}.",
                ]
            )

        return output.model_copy(
            update={
                "status": (
                    AgentExecutionStatus.NEEDS_INPUT
                    if needs_input
                    else AgentExecutionStatus.COMPLETED
                ),
                "findings": findings,
                "normalized_fields": normalized,
                "missing_information": merged_missing,
                "optional_missing_fields": merged_optional_missing,
                "contradictory_fields": merged_contradictions,
                "clarification_questions": merged_questions,
                "warnings": _dedupe([*output.warnings, *merged_contradictions]),
                "requires_human_review": needs_input
                or escalation_triggered
                or output.requires_human_review,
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

    @classmethod
    def _has_sufficient_operational_context(
        cls,
        incident: IncidentCreate,
        omitted_optional: list[str],
        *,
        escalation_triggered: bool,
    ) -> bool:
        """Distinguish sparse/incomplete intakes from complete routine narratives with omitted optional fields."""
        narrative = (incident.narrative_summary or "").strip()
        if not narrative or not (incident.title or "").strip():
            return False
        if any(re.search(pat, narrative, re.IGNORECASE) for pat in cls._INCOMPLETE_NARRATIVE_PATTERNS):
            return False

        word_count = len(narrative.split())
        if (len(narrative) < 30 or word_count < 6) and len(omitted_optional) >= 2 and not escalation_triggered:
            return False

        return True

    @classmethod
    def _detect_missing_fields(
        cls,
        incident: IncidentCreate,
        *,
        escalation_triggered: bool = False,
    ) -> tuple[list[str], list[str], list[str]]:
        omitted_optional: list[str] = []
        questions_for_optional: list[str] = []
        if not incident.reported_at_text or not incident.reported_at_text.strip():
            omitted_optional.append("reported_at_text")
            questions_for_optional.append("When was the concern observed or reported?")
        if not incident.location_context or not incident.location_context.strip():
            omitted_optional.append("location_context")
            questions_for_optional.append("What is the operational location or setting context?")
        # Rule 5: When an explicit escalation rule is already confirmed, never treat
        # immediate_safety_concern_reported as a missing field.
        if incident.immediate_safety_concern_reported is None and not escalation_triggered:
            omitted_optional.append("immediate_safety_concern_reported")
            questions_for_optional.append(
                "Did the reporter indicate an immediate operational safety concern (yes/no)?"
            )
        if not incident.support_requested or not incident.support_requested.strip():
            omitted_optional.append("support_requested")
            questions_for_optional.append("What procedural support or coordination was requested?")

        has_context = cls._has_sufficient_operational_context(
            incident,
            omitted_optional,
            escalation_triggered=escalation_triggered,
        )
        if has_context:
            return [], omitted_optional, []
        return omitted_optional, [], questions_for_optional

    _AFFIRMATIVE_IMMEDIATE_PATTERNS: tuple[str, ...] = EXPLICIT_ESCALATION_POLICY_MARKERS
    _NON_IMMEDIATE_OR_ROUTINE_PATTERNS: tuple[str, ...] = (
        r"\b(?:no|not|without|never)\s+(?:active\s+|apparent\s+)?immediate\s+(?:escalation|safety|concern|risk|threat|danger|emergency|attention)\b",
        r"\bno\s+urgent\s+(?:concern|escalation|risk|threat|emergency)\b",
        r"\bnon[- ]urgent(?:\s+routine)?\s+(?:inquiry|request|referral|check[- ]?in|matter)\b",
        r"\broutine\s+(?:referral|support\s+request|check[- ]?in|inquiry)\s+only\b",
    )
    _POSITIVE_DISTRESS_PATTERNS: tuple[str, ...] = (
        r"\b(?:severe|acute|significant)\s+distress\b",
        r"\bmiss(?:ed|ing)\s+(?:classes|work|school|lectures)\b",
        r"\bdisrupt(?:ed|ion\s+to)\s+(?:daily|routine)\s+(?:functioning|routine|activities)\b",
        r"\bimpact\s+on\s+(?:routine|daily)\s+functioning\b",
    )
    _NEGATED_DISTRESS_PATTERNS: tuple[str, ...] = (
        r"\b(?:no|denies|denied|without|not\s+experiencing)\s+(?:any\s+|significant\s+|acute\s+|severe\s+)?(?:distress|concern|impairment|disruption)\b",
        r"\b(?:never\s+missed|no\s+missed|attending\s+all)\s+(?:classes|work|school|lectures)\b",
        r"\broutine\s+inquiry\s+only\b",
    )
    _POSITIVE_FOLLOWUP_PATTERNS: tuple[str, ...] = (
        r"\bfollow[- ]?up\s+(?:is|has\s+been|was|already)?\s*(?:scheduled|arranged|booked|planned|confirmed)\b",
        r"\b(?:appointment|check[- ]?in)\s+(?:is\s+|has\s+been\s+)?(?:scheduled|booked|arranged)\b",
    )
    _NEGATED_FOLLOWUP_PATTERNS: tuple[str, ...] = (
        r"\bno\s+(?:active\s+|scheduled\s+|confirmed\s+)?follow[- ]?up(?:\s+arrangement)?(?:\s+is\s+(?:currently\s+)?scheduled)?\b",
    )
    _POSITIVE_EXISTING_SUPPORT_PATTERNS: tuple[str, ...] = (
        r"\b(?:advisor|counselor|support\s+coordinator|care\s+team)\s+(?:is\s+|has\s+been\s+|was\s+)?(?:already\s+)?(?:involved|assigned|engaged|notified)\b",
        r"\balready\s+(?:seeing|connected\s+with|working\s+with)\s+(?:an?\s+)?(?:advisor|counselor|coordinator|support)\b",
    )
    _NEGATED_EXISTING_SUPPORT_PATTERNS: tuple[str, ...] = (
        r"\bno\s+(?:assigned\s+|existing\s+|active\s+)?(?:advisor|counselor|support\s+coordinator|support\s+team)\s+(?:is\s+|has\s+been\s+)?(?:involved|assigned|connected)\b",
    )

    @classmethod
    def _detect_contradictions(cls, incident: IncidentCreate) -> tuple[list[str], list[str]]:
        contradictions: list[str] = []
        questions: list[str] = []
        narrative = (incident.narrative_summary or "").strip()
        extra = (incident.additional_context or "").strip()
        combined_text = f"{narrative} {extra}".strip()

        if incident.immediate_safety_concern_reported is False and has_positive_indicator(
            combined_text, cls._AFFIRMATIVE_IMMEDIATE_PATTERNS
        ):
            contradictions.append(
                f"Structured field 'immediate_safety_concern_reported=False' conflicts with statement in narrative/context: '{combined_text[:220]}'."
            )
            questions.append(
                "Clarify whether immediate procedural escalation is required given both statements."
            )
        elif incident.immediate_safety_concern_reported is True and any(
            re.search(pat, combined_text, re.IGNORECASE)
            for pat in cls._NON_IMMEDIATE_OR_ROUTINE_PATTERNS
        ):
            contradictions.append(
                f"Structured field 'immediate_safety_concern_reported=True' conflicts with statement in narrative/context: '{combined_text[:220]}'."
            )
            questions.append(
                "Clarify whether an immediate safety concern was actually reported."
            )

        # Follow-up / narrative vs additional_context contradictions (preserving BOTH statements verbatim).
        if narrative and extra:
            nar_has_distress = has_positive_indicator(narrative, cls._POSITIVE_DISTRESS_PATTERNS)
            ext_has_distress = has_positive_indicator(extra, cls._POSITIVE_DISTRESS_PATTERNS)
            nar_denies_distress = any(re.search(p, narrative, re.IGNORECASE) for p in cls._NEGATED_DISTRESS_PATTERNS)
            ext_denies_distress = any(re.search(p, extra, re.IGNORECASE) for p in cls._NEGATED_DISTRESS_PATTERNS)
            if (nar_has_distress and ext_denies_distress) or (ext_has_distress and nar_denies_distress):
                contradictions.append(
                    f"Follow-up record conflicts with initial narrative without resolution — Statement 1 (narrative): '{narrative[:160]}' vs Statement 2 (follow-up context): '{extra[:160]}'."
                )
                questions.append("Reconcile the conflicting distress/functioning statements between initial report and follow-up.")

            nar_has_fu = has_positive_indicator(narrative, cls._POSITIVE_FOLLOWUP_PATTERNS)
            ext_has_fu = has_positive_indicator(extra, cls._POSITIVE_FOLLOWUP_PATTERNS)
            nar_no_fu = any(re.search(p, narrative, re.IGNORECASE) for p in cls._NEGATED_FOLLOWUP_PATTERNS)
            ext_no_fu = any(re.search(p, extra, re.IGNORECASE) for p in cls._NEGATED_FOLLOWUP_PATTERNS)
            if (nar_has_fu and ext_no_fu) or (ext_has_fu and nar_no_fu):
                contradictions.append(
                    f"Conflicting follow-up status statements preserved — Statement 1 (narrative): '{narrative[:160]}' vs Statement 2 (follow-up context): '{extra[:160]}'."
                )
                questions.append("Confirm whether a follow-up appointment is currently scheduled.")

            nar_has_sup = has_positive_indicator(narrative, cls._POSITIVE_EXISTING_SUPPORT_PATTERNS)
            ext_has_sup = has_positive_indicator(extra, cls._POSITIVE_EXISTING_SUPPORT_PATTERNS)
            nar_no_sup = any(re.search(p, narrative, re.IGNORECASE) for p in cls._NEGATED_EXISTING_SUPPORT_PATTERNS)
            ext_no_sup = any(re.search(p, extra, re.IGNORECASE) for p in cls._NEGATED_EXISTING_SUPPORT_PATTERNS)
            if (nar_has_sup and ext_no_sup) or (ext_has_sup and nar_no_sup):
                contradictions.append(
                    f"Conflicting existing-support statements preserved — Statement 1 (narrative): '{narrative[:160]}' vs Statement 2 (follow-up context): '{extra[:160]}'."
                )
                questions.append("Verify whether authorized support personnel are currently assigned.")

            if (
                has_positive_indicator(extra, cls._AFFIRMATIVE_IMMEDIATE_PATTERNS)
                and any(re.search(p, narrative, re.IGNORECASE) for p in cls._NON_IMMEDIATE_OR_ROUTINE_PATTERNS)
            ) or (
                has_positive_indicator(narrative, cls._AFFIRMATIVE_IMMEDIATE_PATTERNS)
                and any(re.search(p, extra, re.IGNORECASE) for p in cls._NON_IMMEDIATE_OR_ROUTINE_PATTERNS)
            ):
                contradictions.append(
                    f"Conflicting escalation urgency statements preserved — Statement 1 (narrative): '{narrative[:160]}' vs Statement 2 (follow-up context): '{extra[:160]}'."
                )
                questions.append("Confirm urgency status between initial narrative and follow-up record.")

        loc = (incident.location_context or "").strip()
        loc_lower = loc.lower()
        in_person_pat = r"\b(?:on[- ]campus\s+in[- ]person|physical\s+hall|in[- ]person\s+office|campus\s+building)\b"
        if loc_lower and (
            ("remote" in loc_lower or "online" in loc_lower or "virtual" in loc_lower)
            and re.search(in_person_pat, combined_text, re.IGNORECASE)
        ):
            contradictions.append(
                f"Location conflict (remote/online setting vs in-person physical location) — location_context='{loc}' vs narrative/context='{combined_text[:180]}'."
            )
            questions.append("Clarify whether the reported concern occurred remotely or in person.")

        sup = (incident.support_requested or "").strip()
        sup_lower = sup.lower()
        if sup_lower and re.search(r"\bno\s+support\s+(?:requested|needed)\b", sup_lower) and re.search(
            r"\brequest(?:ed|ing)\s+(?:support|referral|coordination|follow[- ]?up)\b",
            combined_text,
            re.IGNORECASE,
        ):
            contradictions.append(
                f"Support conflict preserved — support_requested='{sup}' vs narrative/context='{combined_text[:180]}'."
            )
            questions.append("Clarify the exact support coordination requested.")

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
