"""Human review queue and authorized Reviewer decision service."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.permissions import RoleName
from app.db.models.incident import HumanReview, Incident, ProposedResponse
from app.db.models.user import User
from app.schemas.common import ProviderMode, ReviewDecision
from app.schemas.review import (
    HumanReviewCreate,
    HumanReviewResponse,
    ReviewQueueItem,
)
from app.schemas.workflow import IncidentStatus, validate_incident_transition
from app.services.audit_service import record_audit_event
from app.services.incident_service import (
    IncidentStateError,
    resolve_incident,
    to_incident_detail,
    to_proposal_detail,
)


class SelfReviewForbiddenError(PermissionError):
    """Raised if an incident creator attempts to review or approve their own case."""


def to_review_response(review: HumanReview) -> HumanReviewResponse:
    """Map a HumanReview ORM row to HumanReviewResponse."""
    return HumanReviewResponse(
        id=review.id,
        incident_id=review.incident_id,
        proposed_response_id=review.proposed_response_id,
        reviewer_id=review.reviewer_id,
        reviewer_email=review.reviewer_email,
        decision=ReviewDecision(review.decision),
        rationale=review.rationale,
        review_notes=review.review_notes,
        decided_at=review.decided_at,
    )


def list_review_queue(db: Session) -> list[ReviewQueueItem]:
    """List incidents awaiting human review (prioritizing LEVEL 1 escalations first)."""
    stmt = (
        select(Incident)
        .where(Incident.status == IncidentStatus.AWAITING_HUMAN_REVIEW.value)
        .options(
            selectinload(Incident.proposed_responses).selectinload(
                ProposedResponse.reviews
            ),
            selectinload(Incident.reviews),
        )
        .order_by(Incident.updated_at.asc())
    )
    items: list[ReviewQueueItem] = []
    for inc in db.scalars(stmt).all():
        if not inc.proposed_responses:
            continue
        latest = sorted(inc.proposed_responses, key=lambda p: p.version_number)[-1]
        items.append(
            ReviewQueueItem(
                incident=to_incident_detail(inc),
                proposed_response=to_proposal_detail(latest),
                review_history=[to_review_response(r) for r in inc.reviews],
            )
        )

    def _queue_sort_key(item: ReviewQueueItem) -> tuple[int, str]:
        ca = item.proposed_response.concern_assessment
        is_urgent = bool(
            ca is not None
            and (
                ca.urgency_level == "level_1_immediate_human_attention"
                or ca.escalation_required
            )
        )
        return (0 if is_urgent else 1, item.incident.updated_at.isoformat())

    items.sort(key=_queue_sort_key)
    return items


def get_review_detail(db: Session, incident_ref: str) -> ReviewQueueItem:
    """Return latest proposal and review history for an incident."""
    incident = resolve_incident(db, incident_ref)
    if not incident.proposed_responses:
        raise IncidentStateError(
            f"Incident '{incident.reference_code}' has no proposed response to review yet."
        )
    latest = sorted(incident.proposed_responses, key=lambda p: p.version_number)[-1]
    return ReviewQueueItem(
        incident=to_incident_detail(incident),
        proposed_response=to_proposal_detail(latest),
        review_history=[to_review_response(r) for r in incident.reviews],
    )


def submit_review_decision(
    db: Session,
    incident_ref: str,
    payload: HumanReviewCreate,
    *,
    reviewer: User,
) -> tuple[HumanReviewResponse, Incident]:
    """Record an authorized Reviewer decision (approve, reject, or request_revision)."""
    if RoleName(reviewer.role) != RoleName.REVIEWER:
        raise PermissionError("Only users with the Reviewer role may decide proposals.")

    incident = resolve_incident(db, incident_ref)
    if incident.created_by_id == reviewer.id:
        raise SelfReviewForbiddenError(
            "An incident creator cannot review or approve their own proposal."
        )

    current = IncidentStatus(incident.status)
    if current != IncidentStatus.AWAITING_HUMAN_REVIEW:
        raise IncidentStateError(
            f"Incident '{incident.reference_code}' is in status '{current.value}', "
            "not 'awaiting_human_review'."
        )

    if not incident.proposed_responses:
        raise IncidentStateError(
            f"Incident '{incident.reference_code}' has no proposed response."
        )
    latest_proposal = sorted(
        incident.proposed_responses, key=lambda p: p.version_number
    )[-1]

    decision_map = {
        ReviewDecision.APPROVE: (
            IncidentStatus.APPROVED_BY_REVIEWER,
            "approved",
        ),
        ReviewDecision.REJECT: (
            IncidentStatus.REJECTED_BY_REVIEWER,
            "rejected",
        ),
        ReviewDecision.REQUEST_REVISION: (
            IncidentStatus.REVISION_REQUESTED,
            "revision_requested",
        ),
    }
    target_status, proposal_status = decision_map[payload.decision]
    validate_incident_transition(current, target_status)

    review = HumanReview(
        incident_id=incident.id,
        proposed_response_id=latest_proposal.id,
        reviewer_id=reviewer.id,
        reviewer_email=reviewer.email,
        decision=payload.decision.value,
        rationale=payload.rationale.strip(),
        review_notes=payload.review_notes.strip() if payload.review_notes else None,
    )
    db.add(review)
    db.flush()

    latest_proposal.status = proposal_status
    incident.status = target_status.value

    evidence_refs = [
        {
            "sop_id": ref.get("sop_id"),
            "version_number": ref.get("version_number"),
            "sop_version_id": ref.get("sop_version_id"),
            "section_number": ref.get("section_number"),
            "chunk_id": ref.get("chunk_id"),
        }
        for ref in (latest_proposal.source_references_json or [])
        if isinstance(ref, dict)
    ]
    cited_sops = [
        f"{ref['sop_id']}@{ref['version_number']}"
        for ref in evidence_refs
        if ref.get("sop_id") and ref.get("version_number")
    ]
    record_audit_event(
        db,
        actor_id=reviewer.id,
        actor_role=RoleName(reviewer.role),
        action=f"review.{payload.decision.value}",
        entity_type="human_review",
        entity_id=str(review.id),
        summary=(
            f"Reviewer {reviewer.email} decided '{payload.decision.value}' on "
            f"{incident.reference_code} (proposal v{latest_proposal.version_number})."
        ),
        before_state={"status": current.value},
        after_state={
            "status": target_status.value,
            "proposal_status": proposal_status,
            "proposal_version": latest_proposal.version_number,
            "rationale": review.rationale,
            "cited_sops": cited_sops,
            "evidence_references": evidence_refs,
        },
        trace_id=latest_proposal.trace_id,
        provider=ProviderMode(latest_proposal.provider),
        model=latest_proposal.model,
        commit=False,
    )
    db.commit()
    db.expire_all()

    refreshed_review = db.get(HumanReview, review.id)
    assert refreshed_review is not None
    refreshed_incident = resolve_incident(db, str(incident.id))
    return to_review_response(refreshed_review), refreshed_incident
