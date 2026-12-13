"""Centralized workflow state machines and transition validation."""

from __future__ import annotations

from enum import Enum


class IncidentStatus(str, Enum):
    """Explicit, centrally governed incident workflow statuses."""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    PROCESSING = "processing"
    NEEDS_INFORMATION = "needs_information"
    AWAITING_HUMAN_REVIEW = "awaiting_human_review"
    REVISION_REQUESTED = "revision_requested"
    APPROVED_BY_REVIEWER = "approved_by_reviewer"
    REJECTED_BY_REVIEWER = "rejected_by_reviewer"
    FINALIZED = "finalized"
    CLOSED = "closed"
    PROCESSING_FAILED = "processing_failed"


class SOPStatus(str, Enum):
    """Controlled SOP document lifecycle statuses."""

    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"
    PUBLISHED = "published"
    ARCHIVED = "archived"


INCIDENT_WORKFLOW_TRANSITIONS: dict[IncidentStatus, frozenset[IncidentStatus]] = {
    IncidentStatus.DRAFT: frozenset({IncidentStatus.SUBMITTED}),
    IncidentStatus.SUBMITTED: frozenset({IncidentStatus.PROCESSING}),
    IncidentStatus.PROCESSING: frozenset(
        {
            IncidentStatus.NEEDS_INFORMATION,
            IncidentStatus.AWAITING_HUMAN_REVIEW,
            IncidentStatus.PROCESSING_FAILED,
        }
    ),
    IncidentStatus.NEEDS_INFORMATION: frozenset(
        {IncidentStatus.SUBMITTED, IncidentStatus.PROCESSING}
    ),
    IncidentStatus.AWAITING_HUMAN_REVIEW: frozenset(
        {
            IncidentStatus.APPROVED_BY_REVIEWER,
            IncidentStatus.REJECTED_BY_REVIEWER,
            IncidentStatus.REVISION_REQUESTED,
        }
    ),
    IncidentStatus.REVISION_REQUESTED: frozenset(
        {IncidentStatus.SUBMITTED, IncidentStatus.PROCESSING}
    ),
    IncidentStatus.APPROVED_BY_REVIEWER: frozenset({IncidentStatus.FINALIZED}),
    IncidentStatus.REJECTED_BY_REVIEWER: frozenset(
        {IncidentStatus.CLOSED, IncidentStatus.REVISION_REQUESTED}
    ),
    IncidentStatus.FINALIZED: frozenset({IncidentStatus.CLOSED}),
    IncidentStatus.PROCESSING_FAILED: frozenset(
        {IncidentStatus.PROCESSING, IncidentStatus.SUBMITTED}
    ),
    IncidentStatus.CLOSED: frozenset(),
}


SOP_LIFECYCLE_TRANSITIONS: dict[SOPStatus, frozenset[SOPStatus]] = {
    SOPStatus.DRAFT: frozenset({SOPStatus.REVIEW}),
    SOPStatus.REVIEW: frozenset({SOPStatus.DRAFT, SOPStatus.APPROVED}),
    SOPStatus.APPROVED: frozenset({SOPStatus.REVIEW, SOPStatus.PUBLISHED}),
    SOPStatus.PUBLISHED: frozenset({SOPStatus.ARCHIVED}),
    SOPStatus.ARCHIVED: frozenset(),
}


class InvalidTransitionError(ValueError):
    """Raised when a requested status transition violates workflow rules."""


def validate_incident_transition(
    current: IncidentStatus, target: IncidentStatus
) -> IncidentStatus:
    """Validate an incident workflow transition and enforce the human review gate."""
    allowed = INCIDENT_WORKFLOW_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransitionError(
            f"Invalid incident workflow transition from '{current.value}' to '{target.value}'."
        )
    return target


def validate_sop_transition(current: SOPStatus, target: SOPStatus) -> SOPStatus:
    """Validate an SOP document lifecycle transition."""
    allowed = SOP_LIFECYCLE_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransitionError(
            f"Invalid SOP lifecycle transition from '{current.value}' to '{target.value}'."
        )
    return target
