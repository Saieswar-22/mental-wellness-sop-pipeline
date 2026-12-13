"""Human review gate schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema, ReviewDecision
from app.schemas.incident import IncidentDetail, ProposedResponseDetail


class HumanReviewCreate(BaseSchema):
    """Reviewer decision payload for a proposed incident response plan."""

    decision: ReviewDecision
    rationale: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Mandatory human rationale for approval, rejection, or revision",
    )
    review_notes: Optional[str] = Field(default=None, max_length=3000)


class HumanReviewResponse(HumanReviewCreate):
    """Persisted human review decision record."""

    id: UUID
    incident_id: UUID
    proposed_response_id: UUID
    reviewer_id: UUID
    reviewer_email: Optional[str] = None
    decided_at: datetime


class ReviewQueueItem(BaseSchema):
    """Queue item presenting an incident and latest proposal awaiting review."""

    incident: IncidentDetail
    proposed_response: ProposedResponseDetail
    review_history: list[HumanReviewResponse] = Field(default_factory=list)
