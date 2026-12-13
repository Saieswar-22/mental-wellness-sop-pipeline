"""Operational reports routes (/api/reports)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_permissions
from app.core.permissions import Permission
from app.db.models.audit import AuditEvent
from app.db.models.incident import HumanReview, Incident
from app.db.models.sop import SOPVersion
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.workflow import IncidentStatus, SOPStatus

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/summary")
def get_reports_summary(
    _: User = Depends(require_permissions(Permission.REPORTS_READ)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return persisted operational summary counts (Administrator, Reviewer, Auditor)."""
    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    total_audit_events = db.scalar(select(func.count()).select_from(AuditEvent)) or 0
    total_incidents = db.scalar(select(func.count()).select_from(Incident)) or 0
    awaiting_review = (
        db.scalar(
            select(func.count())
            .select_from(Incident)
            .where(Incident.status == IncidentStatus.AWAITING_HUMAN_REVIEW.value)
        )
        or 0
    )
    total_human_reviews = db.scalar(select(func.count()).select_from(HumanReview)) or 0
    published_sop_versions = (
        db.scalar(
            select(func.count())
            .select_from(SOPVersion)
            .where(SOPVersion.status == SOPStatus.PUBLISHED.value)
        )
        or 0
    )
    status_rows = db.execute(
        select(Incident.status, func.count()).group_by(Incident.status)
    ).all()
    incidents_by_status = {str(st): int(cnt) for st, cnt in status_rows}
    return {
        "total_users": int(total_users),
        "total_audit_events": int(total_audit_events),
        "total_incidents": int(total_incidents),
        "awaiting_human_review_count": int(awaiting_review),
        "total_human_reviews": int(total_human_reviews),
        "published_sop_versions": int(published_sop_versions),
        "incidents_by_status": incidents_by_status,
    }
