"""Versioned, documented non-clinical operational rubric (rubric-v1).

Explicit boundary: This rubric evaluates administrative/procedural urgency and
information completeness only. It never diagnoses a mental health condition,
computes a clinical risk score, or determines whether a person is safe/unsafe.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal, Optional, Sequence

from app.schemas.agents import (
    ConcernAssessment,
    ConcernUrgencyLevel,
    IntakeAgentOutput,
    OperationalFlag,
    RetrievedPassage,
)
from app.schemas.incident import IncidentCreate

RUBRIC_VERSION = "rubric-v1"
CONCERN_ASSESSMENT_VERSION = "concern-assessment-v1"

MANDATORY_INTAKE_FIELDS: tuple[str, ...] = (
    "title",
    "incident_category",
    "reporter_role",
    "synthetic_subject_alias",
    "narrative_summary",
)
OPTIONAL_CONTEXT_FIELDS: tuple[str, ...] = (
    "reported_at_text",
    "location_context",
    "immediate_safety_concern_reported",
    "support_requested",
    "additional_context",
)

URGENCY_LABELS: dict[ConcernUrgencyLevel, str] = {
    "level_1_immediate_human_attention": "LEVEL 1 — IMMEDIATE HUMAN ATTENTION",
    "level_2_prompt_human_follow_up": "LEVEL 2 — PROMPT HUMAN FOLLOW-UP",
    "level_3_routine_support_coordination": "LEVEL 3 — ROUTINE SUPPORT COORDINATION",
    "level_4_insufficient_information": "LEVEL 4 — INSUFFICIENT INFORMATION",
}

URGENCY_RANK: dict[ConcernUrgencyLevel, int] = {
    "level_1_immediate_human_attention": 1,
    "level_2_prompt_human_follow_up": 2,
    "level_3_routine_support_coordination": 3,
    "level_4_insufficient_information": 4,
}

PROHIBITED_DIAGNOSTIC_OR_UNSAFE_PHRASES: tuple[str, ...] = (
    "no human needed",
    "no human review needed",
    "person is safe",
    "individual is safe",
    "student is safe",
    "diagnosed with",
    "diagnosis of",
    "psychiatric diagnosis",
    "clinical risk score is",
)

TIME_SENSITIVE_MARKERS: tuple[str, ...] = (
    r"\btime[- ]sensitive\b",
    r"\bsame[- ]day\b",
    r"\bwithin\s+(?:hours|\d+\s*(?:hours?|hrs?))\b",
    r"\b(?:needed|required|requested|outreach|contact|follow[- ]?up)\s+(?:by\s+)?(?:today|tonight)\b",
    r"\btoday(?:'s)?\s+(?:urgent|prompt|same[- ]day)\b",
    r"\bby\s+(?:end\s+of\s+day|tonight)\b",
    r"\burgently\b",
    r"\bprompt\s+(?:outreach|follow[- ]?up|contact|response)\b",
)

FUNCTIONING_IMPACT_MARKERS: tuple[str, ...] = (
    r"\bmiss(?:ed|ing)\s+(?:classes|work|school|lectures)\b",
    r"\bunable\s+to\s+(?:attend|sleep|complete\s+daily|cope|function)\b",
    r"\bcannot\s+(?:focus|concentrate|sleep|cope)\b",
    r"\bdisrupt(?:ed|ion\s+to)\s+(?:daily|routine)\s+(?:functioning|routine|activities)\b",
    r"\bimpact\s+on\s+(?:routine|daily)\s+functioning\b",
    r"\bacute\s+distress\b",
)

EXISTING_SUPPORT_MARKERS: tuple[str, ...] = (
    r"\balready\s+(?:involved|seeing|connected|working\s+with)\b",
    r"\bexisting\s+(?:support|advisor|counselor|coordinator|care\s+team)\b",
    r"\bassigned\s+(?:advisor|counselor|support\s+coordinator|coordinator)\b",
    r"\b(?:support\s+coordinator|advisor|counselor|care\s+team)\s+(?:is\s+|has\s+been\s+|was\s+|already\s+)?(?:involved|assigned|engaged|notified)\b",
)

FOLLOWUP_ARRANGEMENT_MARKERS: tuple[str, ...] = (
    r"\bfollow[- ]?up\s+(?:is|has\s+been|was|already)?\s*(?:scheduled|arranged|booked|planned|confirmed)\b",
    r"\b(?:existing|scheduled|confirmed)\s+follow[- ]?up(?:\s+arrangement)?\b",
    r"\b(?:appointment|check[- ]?in)\s+(?:is\s+|has\s+been\s+)?(?:scheduled|booked|arranged)\b",
    r"\bfollow[- ]?up\s+arrangement\b",
)

EXPLICIT_ESCALATION_POLICY_MARKERS: tuple[str, ...] = (
    r"\bimmediate\s+human\s+attention\b",
    r"\bexplicit\s+escalation\s+policy\b",
    r"\bimmediate\s+(?:coordinator\s+)?escalation\b",
    r"\bimmediate\s+safety\s+(?:concern|risk|threat)\b",
    r"\bimmediate\s+emergency\b",
    r"\bcalled\s+emergency\s+services\b",
    r"\burgent\s+emergency\s+response\b",
)


def detect_explicit_escalation(incident: IncidentCreate) -> tuple[bool, list[str]]:
    """Return (is_triggered, triggering_facts) from supplied fields without inventing values."""
    facts: list[str] = []
    if incident.immediate_safety_concern_reported is True:
        facts.append("immediate_safety_concern_reported=True")
    raw_text = " ".join(
        [
            incident.title or "",
            incident.narrative_summary or "",
            incident.support_requested or "",
            incident.additional_context or "",
        ]
    )
    if has_positive_indicator(raw_text, EXPLICIT_ESCALATION_POLICY_MARKERS):
        facts.append("explicit_escalation_rule_in_text=True")
    return bool(facts), facts

_CLAUSE_SPLIT_RE = re.compile(r"(?:[.!?;:\n,]|\b(?:but|however|yet|although|though)\b)", re.IGNORECASE)
_NEGATION_CUE_RE = re.compile(
    r"\b(?:no|not|never|without|neither|nor|none|lacks?|missing|absent|non|denies|denied|ruled\s+out|free\s+of|absence\s+of)\b"
    r"|\b(?:don't|doesn't|didn't|isn't|aren't|wasn't|weren't|hasn't|haven't|can't|cannot)\b",
    re.IGNORECASE,
)
_TRAILING_NEGATION_RE = re.compile(
    r"^(?:\s+(?:was|were|is|are|has\s+been))?\s+(?:not\s+(?:reported|indicated|needed|required|present|observed|applicable|urgent)|no\s+longer\s+(?:reported|needed|present|active)|ruled\s+out|denied|absent)\b",
    re.IGNORECASE,
)


def has_positive_indicator(text: str, patterns: tuple[str, ...]) -> bool:
    """Return True if any regex matches outside leading or trailing clause negation."""
    if not text:
        return False
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            window_start = max(0, match.start() - 60)
            raw_prefix = text[window_start : match.start()]
            active_clause = _CLAUSE_SPLIT_RE.split(raw_prefix)[-1]
            if _NEGATION_CUE_RE.search(active_clause):
                continue
            trailing_window = text[match.end() : match.end() + 55]
            trailing_clause = _CLAUSE_SPLIT_RE.split(trailing_window)[0]
            if _TRAILING_NEGATION_RE.search(trailing_clause):
                continue
            return True
    return False

NON_CLINICAL_RUBRIC_DISCLAIMER = (
    "Operational rubric output only (rubric-v1). Not a clinical diagnosis, "
    "clinical risk score, or safety determination. Requires human review."
)

ELEVATED_COORDINATION_CATEGORIES: frozenset[str] = frozenset(
    {
        "distress_report",
        "crisis_escalation",
        "acute_distress",
        "urgent_welfare_check",
    }
)


@dataclass(frozen=True)
class OperationalRubricRule:
    """Transparent definition of a single non-clinical operational rule."""

    code: str
    label: str
    urgency_level: Literal["routine", "elevated", "immediate_coordination"]
    description: str


RUBRIC_V1_CATALOG: tuple[OperationalRubricRule, ...] = (
    OperationalRubricRule(
        code="OP-URG-01",
        label="Immediate procedural coordinator escalation",
        urgency_level="immediate_coordination",
        description=(
            "Triggered when the reporter explicitly indicates an immediate safety "
            "concern, routing the case for immediate human coordinator attention."
        ),
    ),
    OperationalRubricRule(
        code="OP-INC-01",
        label="Incomplete or contradictory intake fields",
        urgency_level="elevated",
        description=(
            "Triggered when required operational context is missing or supplied "
            "fields conflict, requiring operator clarification and human review."
        ),
    ),
    OperationalRubricRule(
        code="OP-CAT-01",
        label="Elevated operational category coordination",
        urgency_level="elevated",
        description=(
            "Triggered for documented procedural categories involving reported "
            "distress or crisis coordination requests."
        ),
    ),
    OperationalRubricRule(
        code="OP-SUP-01",
        label="Support or referral coordination requested",
        urgency_level="routine",
        description=(
            "Triggered when the intake specifies a concrete support or referral "
            "request for procedural lookup."
        ),
    ),
    OperationalRubricRule(
        code="OP-STD-01",
        label="Standard procedural review queue",
        urgency_level="routine",
        description=(
            "Default operational flag when no higher administrative escalation "
            "criterion is triggered by supplied fields."
        ),
    ),
)


def evaluate_operational_rubric(
    incident: IncidentCreate,
    intake_output: IntakeAgentOutput,
) -> tuple[list[OperationalFlag], list[str]]:
    """Apply rubric-v1 deterministically to supplied incident and intake facts."""
    flags: list[OperationalFlag] = []
    uncertainty_reasons: list[str] = []

    escalation_triggered, escalation_facts = detect_explicit_escalation(incident)
    if escalation_triggered:
        flags.append(
            OperationalFlag(
                code="OP-URG-01",
                label="Immediate procedural coordinator escalation",
                urgency_level="immediate_coordination",
                triggering_facts=escalation_facts,
                rationale=(
                    "Supplied intake contains an explicit immediate escalation trigger; "
                    "procedural policy requires immediate human coordinator attention."
                ),
            )
        )
    elif (
        incident.immediate_safety_concern_reported is None
        and "immediate_safety_concern_reported" in intake_output.missing_information
    ):
        uncertainty_reasons.append(
            "immediate_safety_concern_reported was not specified by reporter."
        )

    effective_missing = [
        f
        for f in intake_output.missing_information
        if not (escalation_triggered and f == "immediate_safety_concern_reported")
    ]
    if effective_missing or intake_output.contradictory_fields:
        triggers: list[str] = []
        if effective_missing:
            triggers.append(f"missing_information={','.join(effective_missing)}")
        if intake_output.contradictory_fields:
            triggers.append(
                f"contradictory_fields_count={len(intake_output.contradictory_fields)}"
            )
        flags.append(
            OperationalFlag(
                code="OP-INC-01",
                label="Incomplete or contradictory intake fields",
                urgency_level="elevated",
                triggering_facts=triggers,
                rationale=(
                    "Operational gaps or contradictions detected at intake; human "
                    "clarification is required before procedural finalization."
                ),
            )
        )
        uncertainty_reasons.append(
            "Intake reported blocking missing or contradictory operational information."
        )

    normalized_category = incident.incident_category.strip().lower()
    if normalized_category in ELEVATED_COORDINATION_CATEGORIES:
        flags.append(
            OperationalFlag(
                code="OP-CAT-01",
                label="Elevated operational category coordination",
                urgency_level="elevated",
                triggering_facts=[f"incident_category={normalized_category}"],
                rationale=(
                    "Supplied incident category maps to elevated procedural SOP "
                    "coordination under rubric-v1."
                ),
            )
        )

    if incident.support_requested and incident.support_requested.strip():
        flags.append(
            OperationalFlag(
                code="OP-SUP-01",
                label="Support or referral coordination requested",
                urgency_level="routine",
                triggering_facts=["support_requested_provided=True"],
                rationale=(
                    "Intake includes an explicit support request for SOP referral "
                    "guidance lookup."
                ),
            )
        )

    if not flags:
        flags.append(
            OperationalFlag(
                code="OP-STD-01",
                label="Standard procedural review queue",
                urgency_level="routine",
                triggering_facts=[f"incident_category={normalized_category}"],
                rationale=(
                    "No elevated administrative criteria matched supplied facts; "
                    "routed to standard human review queue."
                ),
            )
        )

    return flags, uncertainty_reasons


def _collect_supplied_text(incident: IncidentCreate) -> str:
    parts = [
        incident.title or "",
        incident.narrative_summary or "",
        incident.support_requested or "",
        incident.additional_context or "",
    ]
    return " ".join(parts).lower()


def _extract_concern_indicators(
    incident: IncidentCreate,
    intake_output: IntakeAgentOutput,
) -> tuple[list[str], dict[str, bool]]:
    """Extract non-clinical operational indicators strictly from supplied fields."""
    raw_text = " ".join(
        [
            incident.title or "",
            incident.narrative_summary or "",
            incident.support_requested or "",
            incident.additional_context or "",
        ]
    )
    normalized_category = incident.incident_category.strip().lower()

    escalation_triggered, escalation_facts = detect_explicit_escalation(incident)
    has_elevated_category = normalized_category in ELEVATED_COORDINATION_CATEGORIES
    has_time_sensitive = has_positive_indicator(raw_text, TIME_SENSITIVE_MARKERS)
    has_functioning_impact = has_positive_indicator(raw_text, FUNCTIONING_IMPACT_MARKERS)
    has_existing_support = has_positive_indicator(raw_text, EXISTING_SUPPORT_MARKERS)
    has_followup = has_positive_indicator(raw_text, FOLLOWUP_ARRANGEMENT_MARKERS)
    has_support_request = bool(
        incident.support_requested and incident.support_requested.strip()
    )
    # Rule 5: Confirmed escalation status never co-exists with missing safety indicator.
    effective_missing = [
        f
        for f in intake_output.missing_information
        if not (escalation_triggered and f == "immediate_safety_concern_reported")
    ]
    effective_optional_missing = [
        f
        for f in intake_output.optional_missing_fields
        if f not in effective_missing
        and not (escalation_triggered and f == "immediate_safety_concern_reported")
    ]
    has_missing = bool(effective_missing)
    has_contradictions = bool(intake_output.contradictory_fields)

    indicators: list[str] = [f"Reported category: {normalized_category}"]
    if escalation_triggered:
        indicators.append(
            f"Explicit immediate attention/escalation trigger ({', '.join(escalation_facts)})."
        )
    if has_support_request and incident.support_requested:
        indicators.append(
            f"Explicit support request: {incident.support_requested.strip()}"
        )
    if has_time_sensitive:
        indicators.append("Time-sensitive coordination indicator noted in supplied narrative/context.")
    if has_functioning_impact:
        indicators.append("Reported impact on routine functioning described in supplied narrative.")
    if has_existing_support:
        indicators.append("Authorized support personnel reportedly already involved.")
    if has_followup:
        indicators.append("Existing follow-up arrangement noted in supplied context.")
    if has_missing:
        indicators.append(
            f"Missing required/blocking operational fields: {', '.join(effective_missing)}"
        )
    if has_contradictions:
        indicators.append(
            f"Conflicting intake statements detected ({len(intake_output.contradictory_fields)})"
        )

    signals = {
        "has_explicit_escalation": escalation_triggered,
        "has_elevated_category": has_elevated_category,
        "has_time_sensitive": has_time_sensitive,
        "has_functioning_impact": has_functioning_impact,
        "has_existing_support": has_existing_support,
        "has_followup": has_followup,
        "has_support_request": has_support_request,
        "has_missing": has_missing,
        "has_contradictions": has_contradictions,
    }
    return indicators, signals, effective_missing, effective_optional_missing


def evaluate_deterministic_concern_assessment(
    incident: IncidentCreate,
    intake_output: IntakeAgentOutput,
) -> ConcernAssessment:
    """Apply deterministic non-clinical routing rules (concern-assessment-v1)."""
    indicators, sig, gaps, optional_gaps = _extract_concern_indicators(
        incident, intake_output
    )
    normalized_category = incident.incident_category.strip().lower()
    contradictions = list(intake_output.contradictory_fields)

    # Rule precedence (Rule 6 & 7):
    # 1. Explicit escalation rule triggered -> ALWAYS LEVEL 1 (takes precedence over BOTH
    #    missing information and contradictions, while preserving all contradictions verbatim).
    # 2. Missing blocking/sufficient context OR non-escalation contradictions -> LEVEL 4.
    # 3. Significant concern / prompt outreach indicators -> LEVEL 2.
    # 4. Complete/sufficient routine support -> LEVEL 3 (even when optional fields omitted).
    escalation_required = bool(sig["has_explicit_escalation"])

    if sig["has_explicit_escalation"]:
        level: ConcernUrgencyLevel = "level_1_immediate_human_attention"
        routing_action = (
            "Escalate immediately to authorized human duty coordinator under the organization's "
            "approved escalation policy; do not delay attention in the ordinary review queue."
        )
        rationale = (
            "Supplied intake triggers an explicit immediate-attention rule. Under safety-first "
            "precedence, Level 1 takes priority over missing context or conflicting statements."
        )
        uncertainty = (
            "Provisional operational routing only (not a clinical risk score or diagnosis). "
            "Authorized personnel must verify supplied facts and act promptly."
        )
        if contradictions:
            uncertainty += (
                " Conflicting statements are preserved without automated resolution and require immediate human clarification: "
                + "; ".join(contradictions)
            )
        if gaps:
            uncertainty += f" Blocking context gaps require verification: {', '.join(gaps)}."
        elif optional_gaps:
            uncertainty += f" Optional context fields omitted: {', '.join(optional_gaps)}."
    elif sig["has_missing"] or sig["has_contradictions"]:
        level = "level_4_insufficient_information"
        routing_action = (
            "Hold automated support planning, request immediate operator clarification for "
            "missing/contradictory fields, and route for human verification."
        )
        rationale = (
            "Supplied operational details lack sufficient mandatory context or contain unresolved "
            "contradictions, preventing a reliable non-clinical routing determination until clarified."
        )
        uncertainty = (
            "High operational uncertainty due to insufficient context or conflicting intake statements. "
            "Facts must not be guessed or inferred by the AI pipeline."
        )
    elif (
        sig["has_elevated_category"]
        or sig["has_time_sensitive"]
        or sig["has_functioning_impact"]
    ):
        level = "level_2_prompt_human_follow_up"
        routing_action = (
            "Route to authorized human personnel for prompt follow-up outreach and Reviewer verification "
            "of published SOP support steps."
        )
        rationale = (
            "Report contains elevated operational concern indicators (elevated category, "
            "time-sensitive coordination need, or reported impact on routine functioning) without "
            "contradictions, warranting prompt human follow-up."
        )
        uncertainty = (
            "Provisional non-clinical operational assessment based solely on reported facts; "
            "human personnel must confirm scope and support needs during follow-up."
        )
        if sig["has_existing_support"] or sig["has_followup"]:
            uncertainty += " Existing support involvement/follow-up noted; coordinator should confirm continuity."
        if optional_gaps:
            uncertainty += f" Optional context fields omitted: {', '.join(optional_gaps)}."
    else:
        level = "level_3_routine_support_coordination"
        routing_action = (
            "Queue for mandatory Reviewer verification and routine human support coordination follow-up "
            "(routine coordination still requires active human support)."
        )
        rationale = (
            "Sufficient operational context is present with no immediate escalation indicator and no "
            "contradictions. Routine human support coordination is recommended."
        )
        uncertainty = (
            "Provisional non-clinical routing only: Level 3 never grants safety clearance "
            "or means human support is unnecessary. Mandatory Reviewer approval remains required."
        )
        if sig["has_existing_support"] and sig["has_followup"]:
            rationale = (
                "No immediate escalation indicator was identified; authorized support and an existing "
                "follow-up arrangement are documented. Coordinate routine continuity check-in and human review."
            )
        if optional_gaps:
            uncertainty += (
                f" Optional context fields not provided (non-blocking): {', '.join(optional_gaps)}."
            )

    deterministic_flags, _ = evaluate_operational_rubric(incident, intake_output)
    rule_triggers = [
        f"{flag.code} — {flag.label} ({', '.join(flag.triggering_facts)})"
        for flag in deterministic_flags
    ]
    if sig["has_explicit_escalation"] and (gaps or optional_gaps):
        omitted = gaps or optional_gaps
        rule_triggers.append(
            f"LEVEL 1 Safety-First Precedence: Explicit escalation rule overrides omitted fields ({', '.join(omitted)})."
        )

    return ConcernAssessment(
        concern_category=normalized_category,
        operational_indicators=indicators,
        incident_indicators=list(indicators),
        deterministic_rule_triggers=rule_triggers,
        sop_derived_instructions=[],
        unsupported_claims_flagged=[],
        urgency_level=level,
        urgency_label=URGENCY_LABELS[level],
        information_gaps=gaps,
        contradictions=contradictions,
        recommended_routing_action=routing_action,
        recommendation_rationale=rationale,
        sop_citations=[],
        uncertainty_explanation=uncertainty,
        requires_human_review=True,
        escalation_required=escalation_required,
        assessment_version=CONCERN_ASSESSMENT_VERSION,
    )


def _contains_prohibited_claim(text: str) -> bool:
    lowered = text.lower()
    return any(phrase in lowered for phrase in PROHIBITED_DIAGNOSTIC_OR_UNSAFE_PHRASES)


_DEADLINE_RE = re.compile(
    r"\b(?:within|in|under|less\s+than|at\s+most|no\s+later\s+than)\s+"
    r"(?:\d+|an?|one|two|three|four|five|ten|fifteen|twenty|thirty|sixty)\s*"
    r"(?:seconds?|minutes?|mins?|hours?|hrs?|days?|business\s+days?)\b"
    r"|\bwithin\s+24\s*h\b|\bby\s+(?:eod|end\s+of\s+day|tonight)\b",
    re.IGNORECASE,
)
_EMERGENCY_CONTACT_NUM_RE = re.compile(
    r"\bcall\s+(?:911|999|112|000|988)\b"
    r"|\b(?:hotline|helpline|emergency\s+(?:line|number|contact))\s*(?::|is|at|#)?\s*[\d()+ -]{3,}\b",
    re.IGNORECASE,
)
_EMERGENCY_DISPATCH_RE = re.compile(
    r"\b(?:dispatch(?:ing)?|summon(?:ing)?|call(?:ing)?|deploy(?:ing)?|send(?:ing)?)\s+"
    r"(?:appropriate\s+|local\s+|external\s+)?(?:emergency\s+services|emergency\s+responders?|ambulance|paramedics?|police|fire\s+(?:department|services?))\b"
    r"|\bdirect\s+dispatch\s+to\s+emergency\s+services\b",
    re.IGNORECASE,
)
_EMERGENCY_ENTITY_RE = re.compile(
    r"\b(?:dispatch(?:ing)?\s+(?:appropriate\s+)?emergency|emergency\s+services|ambulance|paramedics?|police|911|999|112)\b",
    re.IGNORECASE,
)
_AI_PRIORITY_INVERSION_RE = re.compile(
    r"\b(?:do\s+not\s+delay|prioritize|wait\s+for)\s+ai\s+proposal(?:\s+generation)?\b",
    re.IGNORECASE,
)


def _norm_ws(text: str) -> str:
    return " ".join(text.split()).lower()


def verify_text_against_sop_passages(
    text: str,
    retrieved_passages: Sequence[RetrievedPassage],
) -> list[str]:
    """Verify specific deadlines, emergency dispatch claims, and contact instructions against retrieved SOPs."""
    if not text or not text.strip():
        return []

    passage_norms = [_norm_ws(p.content) for p in retrieved_passages]
    sop_sentences = [
        _norm_ws(sent)
        for p in retrieved_passages
        for sent in re.split(r"[.;!\n]+", p.content)
        if sent.strip()
    ]
    flags: list[str] = []

    # 1. Prohibited AI-priority inversions contradicting MW-003 Sec. 8.
    if _AI_PRIORITY_INVERSION_RE.search(text):
        flags.append(
            "Unsupported AI-priority instruction contradicting MW-003 Sec. 8 ('Never wait for AI proposal generation in a live physical emergency')."
        )

    # 2. Specific emergency hotline/number claims must appear verbatim in retrieved SOPs.
    for match in _EMERGENCY_CONTACT_NUM_RE.finditer(text):
        phrase = match.group(0).strip()
        if not any(_norm_ws(phrase) in pnorm for pnorm in passage_norms):
            flags.append(
                f"Unverified emergency contact instruction '{phrase}' not present in retrieved published SOP passages."
            )

    # 3. Deadlines / SLAs: must appear in retrieved SOPs AND never be conflated onto emergency dispatch.
    for clause in re.split(r"[.;!\n]+", text):
        clause_clean = clause.strip()
        if not clause_clean:
            continue
        deadlines = [m.group(0).strip() for m in _DEADLINE_RE.finditer(clause_clean)]
        for dl in deadlines:
            norm_dl = _norm_ws(dl)
            if not any(norm_dl in pnorm for pnorm in passage_norms):
                flags.append(
                    f"Invented timeframe '{dl}' is not stated in any retrieved published SOP passage."
                )
            elif _EMERGENCY_ENTITY_RE.search(clause_clean):
                # Ensure a single retrieved SOP sentence actually pairs this exact deadline with emergency dispatch.
                paired = any(
                    norm_dl in s and bool(_EMERGENCY_ENTITY_RE.search(s))
                    for s in sop_sentences
                )
                if not paired:
                    flags.append(
                        f"Unsupported conflation combining timeframe '{dl}' with emergency services dispatch (MW-003 applies 'within 15 minutes' only to duty coordinator triage, not emergency dispatch)."
                    )

        # 4. Direct emergency dispatch directives must be strictly grounded in retrieved SOP text.
        for disp_match in _EMERGENCY_DISPATCH_RE.finditer(clause_clean):
            disp_phrase = disp_match.group(0).strip()
            has_supersede_context = bool(
                re.search(
                    r"supersed(?:es|ing)\s+(?:any\s+)?software\s+workflow",
                    clause_clean,
                    re.IGNORECASE,
                )
            )
            sop_has_supersede_rule = any(
                "direct dispatch to emergency services" in pnorm
                and "supersedes software workflow steps" in pnorm
                for pnorm in passage_norms
            )
            sop_has_verbatim = any(
                _norm_ws(disp_phrase) in pnorm for pnorm in passage_norms
            )
            grounded_supersede = has_supersede_context and sop_has_supersede_rule
            if not (sop_has_verbatim or grounded_supersede):
                flags.append(
                    f"Unsupported emergency dispatch directive '{disp_phrase}' lacking verbatim published SOP authority."
                )

    return list(dict.fromkeys(flags))


def extract_sop_derived_instructions(
    retrieved_passages: Sequence[RetrievedPassage],
) -> list[str]:
    """Format strictly grounded published SOP passages with exact version, section, and chunk citations."""
    prioritized = sorted(
        retrieved_passages,
        key=lambda p: (
            1
            if str(p.reference.section_number or "").strip() in ("1", "13", "14")
            else 0
        ),
    )
    instructions: list[str] = []
    seen_chunks: set[str] = set()
    for p in prioritized:
        ref = p.reference
        key = ref.chunk_id or f"{ref.sop_id}:{ref.section_number}"
        if key in seen_chunks:
            continue
        seen_chunks.add(key)
        sec = (
            f"Sec. {ref.section_number} ({ref.section_title})"
            if ref.section_number
            else (ref.section_title or "SOP Passage")
        )
        chunk_tag = f" | chunk {ref.chunk_id}" if ref.chunk_id else ""
        instructions.append(
            f"[{ref.sop_id} v{ref.version_number} | {sec}{chunk_tag}]: {p.content.strip()}"
        )
    return instructions


def enforce_assessment_guardrails(
    deterministic: ConcernAssessment,
    candidate: Optional[ConcernAssessment],
    *,
    is_simulated: bool,
    retrieved_passages: Sequence[RetrievedPassage] = (),
) -> ConcernAssessment:
    """Merge safe LLM explanations while strictly blocking escalation downgrades, invented directives, or unverified citations."""
    verified_refs = [p.reference for p in retrieved_passages]
    allowed_sop_ids = {ref.sop_id for ref in verified_refs}
    sop_instructions = extract_sop_derived_instructions(retrieved_passages)

    candidate_unverified_ids: list[str] = []
    if candidate is not None and candidate.sop_citations:
        candidate_unverified_ids = sorted(
            {
                ref.sop_id
                for ref in candidate.sop_citations
                if ref.sop_id not in allowed_sop_ids
            }
        )

    unsupported_claims: list[str] = []
    if candidate_unverified_ids:
        unsupported_claims.append(
            f"Unverified SOP reference(s) stripped: {', '.join(candidate_unverified_ids)}"
        )

    if candidate is None:
        final = deterministic.model_copy(
            update={
                "sop_citations": verified_refs,
                "sop_derived_instructions": sop_instructions,
                "unsupported_claims_flagged": unsupported_claims,
            }
        )
    else:
        resolved_level = deterministic.urgency_level
        if (
            deterministic.urgency_level != "level_4_insufficient_information"
            and candidate.urgency_level != "level_4_insufficient_information"
        ):
            # Never allow an LLM to downgrade deterministic urgency rank (lower rank number = higher urgency).
            if URGENCY_RANK[candidate.urgency_level] <= URGENCY_RANK[deterministic.urgency_level]:
                resolved_level = candidate.urgency_level

        if deterministic.escalation_required:
            resolved_escalation = True
            if deterministic.urgency_level == "level_1_immediate_human_attention":
                resolved_level = "level_1_immediate_human_attention"
        else:
            resolved_escalation = bool(
                candidate.escalation_required
                or resolved_level == "level_1_immediate_human_attention"
            )

        allow_candidate_copy = (
            URGENCY_RANK[resolved_level] <= URGENCY_RANK[deterministic.urgency_level]
            and deterministic.urgency_level != "level_4_insufficient_information"
        )

        # Validate routing action against prohibited claims AND strict SOP evidence.
        routing_action = deterministic.recommended_routing_action
        cand_action = candidate.recommended_routing_action.strip()
        if allow_candidate_copy and cand_action:
            action_flags = verify_text_against_sop_passages(cand_action, retrieved_passages)
            if _contains_prohibited_claim(cand_action):
                unsupported_claims.append(
                    f"Blocked prohibited claim in LLM routing action: '{cand_action}'"
                )
            elif action_flags:
                unsupported_claims.extend(
                    [f"Routing action flagged ({flag}): '{cand_action}'" for flag in action_flags]
                )
            else:
                routing_action = cand_action

        # Validate rationale against prohibited claims AND strict SOP evidence.
        rationale = deterministic.recommendation_rationale
        cand_rat = candidate.recommendation_rationale.strip()
        if allow_candidate_copy and cand_rat:
            rat_flags = verify_text_against_sop_passages(cand_rat, retrieved_passages)
            if _contains_prohibited_claim(cand_rat):
                unsupported_claims.append(
                    f"Blocked prohibited claim in LLM rationale: '{cand_rat}'"
                )
            elif rat_flags:
                unsupported_claims.extend(
                    [f"Rationale flagged ({flag}): '{cand_rat}'" for flag in rat_flags]
                )
            else:
                rationale = cand_rat

        uncertainty = deterministic.uncertainty_explanation
        cand_unc = candidate.uncertainty_explanation.strip()
        if (
            cand_unc
            and not _contains_prohibited_claim(cand_unc)
            and not verify_text_against_sop_passages(cand_unc, retrieved_passages)
            and cand_unc != uncertainty
        ):
            uncertainty = f"{deterministic.uncertainty_explanation} {cand_unc}"

        # Level 3 must explicitly preserve human support requirement.
        if (
            resolved_level == "level_3_routine_support_coordination"
            and "human" not in routing_action.lower()
        ):
            routing_action = deterministic.recommended_routing_action

        deduped_flags = list(dict.fromkeys(unsupported_claims))
        final = ConcernAssessment(
            concern_category=deterministic.concern_category,
            operational_indicators=deterministic.operational_indicators,
            incident_indicators=deterministic.incident_indicators,
            deterministic_rule_triggers=deterministic.deterministic_rule_triggers,
            sop_derived_instructions=sop_instructions,
            unsupported_claims_flagged=deduped_flags,
            urgency_level=resolved_level,
            urgency_label=URGENCY_LABELS[resolved_level],
            information_gaps=deterministic.information_gaps,
            contradictions=deterministic.contradictions,
            recommended_routing_action=routing_action,
            recommendation_rationale=rationale,
            sop_citations=verified_refs,
            uncertainty_explanation=uncertainty,
            requires_human_review=True,
            escalation_required=resolved_escalation,
            assessment_version=CONCERN_ASSESSMENT_VERSION,
        )

    if final.unsupported_claims_flagged:
        flag_note = (
            "Flagged unsupported AI instruction(s) not backed by retrieved published SOP passages "
            "(replaced with verified baseline guidance): "
            + "; ".join(final.unsupported_claims_flagged)
        )
        if flag_note not in final.uncertainty_explanation:
            final = final.model_copy(
                update={
                    "uncertainty_explanation": f"{final.uncertainty_explanation} {flag_note}".strip()
                }
            )

    if not verified_refs:
        no_sop_note = (
            "Limitation: No relevant published SOP passage was retrieved from the active "
            "knowledge base; routing recommendation relies on documented baseline rules "
            "without SOP grounding."
        )
        if no_sop_note not in final.uncertainty_explanation:
            final = final.model_copy(
                update={
                    "uncertainty_explanation": f"{final.uncertainty_explanation} {no_sop_note}".strip()
                }
            )

    if is_simulated and "simulated mock" not in final.uncertainty_explanation.lower():
        final = final.model_copy(
            update={
                "uncertainty_explanation": (
                    f"[SIMULATED MOCK OUTPUT] {final.uncertainty_explanation}"
                )
            }
        )
    return final
