"""Unit tests for incident workflow and SOP lifecycle state machines."""

from __future__ import annotations

import unittest

from app.schemas.workflow import (
    IncidentStatus,
    InvalidTransitionError,
    SOPStatus,
    validate_incident_transition,
    validate_sop_transition,
)


class WorkflowTransitionTests(unittest.TestCase):
    """Verify valid transitions and enforced gates in both state machines."""

    def test_incident_happy_path_requires_human_approval_before_finalized(self) -> None:
        self.assertEqual(
            validate_incident_transition(
                IncidentStatus.DRAFT, IncidentStatus.SUBMITTED
            ),
            IncidentStatus.SUBMITTED,
        )
        self.assertEqual(
            validate_incident_transition(
                IncidentStatus.SUBMITTED, IncidentStatus.PROCESSING
            ),
            IncidentStatus.PROCESSING,
        )
        self.assertEqual(
            validate_incident_transition(
                IncidentStatus.PROCESSING, IncidentStatus.AWAITING_HUMAN_REVIEW
            ),
            IncidentStatus.AWAITING_HUMAN_REVIEW,
        )
        self.assertEqual(
            validate_incident_transition(
                IncidentStatus.AWAITING_HUMAN_REVIEW,
                IncidentStatus.APPROVED_BY_REVIEWER,
            ),
            IncidentStatus.APPROVED_BY_REVIEWER,
        )
        self.assertEqual(
            validate_incident_transition(
                IncidentStatus.APPROVED_BY_REVIEWER, IncidentStatus.FINALIZED
            ),
            IncidentStatus.FINALIZED,
        )
        self.assertEqual(
            validate_incident_transition(
                IncidentStatus.FINALIZED, IncidentStatus.CLOSED
            ),
            IncidentStatus.CLOSED,
        )

    def test_cannot_bypass_human_review_to_finalize(self) -> None:
        for status in (
            IncidentStatus.DRAFT,
            IncidentStatus.SUBMITTED,
            IncidentStatus.PROCESSING,
            IncidentStatus.NEEDS_INFORMATION,
            IncidentStatus.AWAITING_HUMAN_REVIEW,
            IncidentStatus.REVISION_REQUESTED,
            IncidentStatus.REJECTED_BY_REVIEWER,
        ):
            with self.assertRaises(InvalidTransitionError):
                validate_incident_transition(status, IncidentStatus.FINALIZED)

    def test_closed_incident_is_terminal(self) -> None:
        for target in IncidentStatus:
            with self.assertRaises(InvalidTransitionError):
                validate_incident_transition(IncidentStatus.CLOSED, target)

    def test_sop_lifecycle_transitions(self) -> None:
        self.assertEqual(
            validate_sop_transition(SOPStatus.DRAFT, SOPStatus.REVIEW),
            SOPStatus.REVIEW,
        )
        self.assertEqual(
            validate_sop_transition(SOPStatus.REVIEW, SOPStatus.APPROVED),
            SOPStatus.APPROVED,
        )
        self.assertEqual(
            validate_sop_transition(SOPStatus.APPROVED, SOPStatus.PUBLISHED),
            SOPStatus.PUBLISHED,
        )
        self.assertEqual(
            validate_sop_transition(SOPStatus.PUBLISHED, SOPStatus.ARCHIVED),
            SOPStatus.ARCHIVED,
        )

    def test_sop_cannot_skip_review_or_mutate_published_to_draft(self) -> None:
        with self.assertRaises(InvalidTransitionError):
            validate_sop_transition(SOPStatus.DRAFT, SOPStatus.PUBLISHED)
        with self.assertRaises(InvalidTransitionError):
            validate_sop_transition(SOPStatus.PUBLISHED, SOPStatus.DRAFT)
        with self.assertRaises(InvalidTransitionError):
            validate_sop_transition(SOPStatus.ARCHIVED, SOPStatus.PUBLISHED)


if __name__ == "__main__":
    unittest.main()
