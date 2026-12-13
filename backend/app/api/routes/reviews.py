"""Human review queue and Reviewer-only decision routes (/api/reviews)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_permissions
from app.core.permissions import Permission
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.review import (
    HumanReviewCreate,
    HumanReviewResponse,
    ReviewQueueItem,
)
from app.schemas.workflow import InvalidTransitionError
from app.services.incident_service import (
    IncidentAccessDeniedError,
    IncidentNotFoundError,
    IncidentStateError,
    ensure_incident_read_access,
    resolve_incident,
    to_incident_detail,
)
from app.services.review_service import (
    SelfReviewForbiddenError,
    get_review_detail,
    list_review_queue,
    submit_review_decision,
    to_review_response,
)

router = APIRouter(prefix="/api/reviews", tags=["reviews"])


def _handle_review_error(exc: Exception) -> HTTPException:
    if isinstance(exc, IncidentNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(
        exc, (SelfReviewForbiddenError, IncidentAccessDeniedError, PermissionError)
    ):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, (IncidentStateError, InvalidTransitionError)):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    raise exc


@router.get("/queue", response_model=list[ReviewQueueItem])
def get_review_queue(
    _: User = Depends(require_permissions(Permission.REPORTS_READ)),
    db: Session = Depends(get_db),
) -> list[ReviewQueueItem]:
    """List incidents awaiting human review with proposed plans and SOP citations."""
    return list_review_queue(db)


@router.get("/{incident_ref}", response_model=ReviewQueueItem)
def get_review_proposal_detail(
    incident_ref: str,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> ReviewQueueItem:
    """Retrieve latest proposed response, SOP passages, and review history."""
    try:
        incident = resolve_incident(db, incident_ref)
        ensure_incident_read_access(incident, current_user)
        return get_review_detail(db, incident_ref)
    except (
        IncidentNotFoundError,
        IncidentAccessDeniedError,
        IncidentStateError,
    ) as exc:
        raise _handle_review_error(exc) from exc


@router.get("/{incident_ref}/history", response_model=list[HumanReviewResponse])
def get_review_history(
    incident_ref: str,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> list[HumanReviewResponse]:
    """Retrieve chronological human review decisions for an incident."""
    try:
        incident = resolve_incident(db, incident_ref)
        ensure_incident_read_access(incident, current_user)
        return [to_review_response(r) for r in incident.reviews]
    except (IncidentNotFoundError, IncidentAccessDeniedError) as exc:
        raise _handle_review_error(exc) from exc


@router.post("/{incident_ref}/decide")
def submit_review_decision_endpoint(
    incident_ref: str,
    payload: HumanReviewCreate,
    current_user: User = Depends(require_permissions(Permission.REVIEW_DECIDE)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Record a Reviewer decision (approve, reject, request_revision) — Reviewer only."""
    try:
        review, incident = submit_review_decision(
            db, incident_ref, payload, reviewer=current_user
        )
        return {
            "review": review.model_dump(mode="json"),
            "incident": to_incident_detail(incident).model_dump(mode="json"),
        }
    except (
        IncidentNotFoundError,
        SelfReviewForbiddenError,
        PermissionError,
        IncidentStateError,
        InvalidTransitionError,
    ) as exc:
        raise _handle_review_error(exc) from exc
