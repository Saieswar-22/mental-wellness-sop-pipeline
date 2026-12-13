"""Audit trail routes (/api/audit)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_permissions
from app.core.permissions import Permission
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.audit import AuditEventResponse
from app.services.audit_service import list_audit_events

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=list[AuditEventResponse])
def get_audit_events(
    limit: int = 50,
    offset: int = 0,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    _: User = Depends(require_permissions(Permission.AUDIT_READ)),
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    """Read audit trail events (Administrator and Auditor only)."""
    events = list_audit_events(
        db, limit=limit, offset=offset, action=action, entity_type=entity_type
    )
    return [AuditEventResponse.model_validate(e) for e in events]
