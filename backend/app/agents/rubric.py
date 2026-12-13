"""Versioned, documented non-clinical operational rubric (rubric-v1).

Explicit boundary: This rubric evaluates administrative/procedural urgency and
information completeness only. It never diagnoses a mental health condition,
computes a clinical risk score, or determines whether a person is safe/unsafe.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.schemas.agents import IntakeAgentOutput, OperationalFlag
from app.schemas.incident import IncidentCreate

RUBRIC_VERSION = "rubric-v1"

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

    if incident.immediate_safety_concern_reported is True:
        flags.append(
            OperationalFlag(
                code="OP-URG-01",
                label="Immediate procedural coordinator escalation",
                urgency_level="immediate_coordination",
                triggering_facts=["immediate_safety_concern_reported=True"],
                rationale=(
                    "Reporter explicitly flagged an immediate concern; procedural "
                    "policy requires prompt human coordinator escalation."
                ),
            )
        )
    elif incident.immediate_safety_concern_reported is None:
        uncertainty_reasons.append(
            "immediate_safety_concern_reported was not specified by reporter."
        )

    if intake_output.missing_information or intake_output.contradictory_fields:
        triggers: list[str] = []
        if intake_output.missing_information:
            triggers.append(
                f"missing_information={','.join(intake_output.missing_information)}"
            )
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
            "Intake reported missing or contradictory operational information."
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
