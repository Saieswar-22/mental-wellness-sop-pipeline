"""Human review routes (/api/reviews) enforcing Reviewer-only decision RBAC.

Full review queue persistence and finalization gate will be completed in Phase 6.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies.auth import require_permissions
from app.core.permissions import Permission
from app.db.models.user import User
from app.schemas.review import HumanReviewCreate

router = APIRouter(prefix="/api/reviews", tags=["reviews"])


@router.post("/{incident_id}/decide", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def submit_review_decision(
    incident_id: str,
    payload: HumanReviewCreate,
    _: User = Depends(require_permissions(Permission.REVIEW_DECIDE)),
) -> None:
    """Record a Reviewer decision on a proposed response plan (Reviewer only)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=(
            f"Human review decision '{payload.decision.value}' for incident "
            f"'{incident_id}' is authorized and scheduled for Phase 6."
        ),
    )
