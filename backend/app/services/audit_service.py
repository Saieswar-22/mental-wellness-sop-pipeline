"""Audit trail persistence and query service."""

from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import RoleName
from app.db.models.audit import AuditEvent
from app.schemas.common import ProviderMode


def record_audit_event(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: str,
    summary: str,
    actor_id: Optional[UUID] = None,
    actor_role: Optional[RoleName | str] = None,
    before_state: Optional[dict[str, Any]] = None,
    after_state: Optional[dict[str, Any]] = None,
    trace_id: Optional[str] = None,
    provider: Optional[ProviderMode | str] = None,
    model: Optional[str] = None,
    commit: bool = True,
) -> AuditEvent:
    """Persist an immutable audit event."""
    role_val = (
        actor_role.value if isinstance(actor_role, RoleName) else actor_role
    )
    provider_val = (
        provider.value if isinstance(provider, ProviderMode) else provider
    )
    event = AuditEvent(
        actor_id=actor_id,
        actor_role=role_val,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        before_state=before_state,
        after_state=after_state,
        trace_id=trace_id,
        provider=provider_val,
        model=model,
    )
    db.add(event)
    if commit:
        db.commit()
        db.refresh(event)
    return event


def list_audit_events(
    db: Session,
    *,
    limit: int = 50,
    offset: int = 0,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
) -> list[AuditEvent]:
    """Query audit events ordered newest-first."""
    stmt = select(AuditEvent)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    stmt = stmt.order_by(AuditEvent.created_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())
