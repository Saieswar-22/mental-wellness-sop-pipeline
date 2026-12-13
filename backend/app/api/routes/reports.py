"""Operational reports routes (/api/reports)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_permissions
from app.core.permissions import Permission
from app.db.models.audit import AuditEvent
from app.db.models.user import User
from app.db.session import get_db

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/summary")
def get_reports_summary(
    _: User = Depends(require_permissions(Permission.REPORTS_READ)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return persisted operational summary counts (Administrator, Reviewer, Auditor)."""
    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    total_audit_events = db.scalar(select(func.count()).select_from(AuditEvent)) or 0
    return {
        "total_users": int(total_users),
        "total_audit_events": int(total_audit_events),
        "note": "Incident and SOP reporting metrics expand in Phases 4-8.",
    }
