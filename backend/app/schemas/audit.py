"""Audit trail event schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import Field

from app.core.permissions import RoleName
from app.schemas.common import BaseSchema, ProviderMode


class AuditEventCreate(BaseSchema):
    """Structured audit log entry created by backend services."""

    actor_id: Optional[UUID] = None
    actor_role: Optional[RoleName] = None
    action: str = Field(..., min_length=2, max_length=120)
    entity_type: str = Field(..., min_length=2, max_length=80)
    entity_id: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=2, max_length=500)
    before_state: Optional[dict[str, Any]] = None
    after_state: Optional[dict[str, Any]] = None
    trace_id: Optional[str] = Field(default=None, max_length=100)
    provider: Optional[ProviderMode] = None
    model: Optional[str] = Field(default=None, max_length=100)


class AuditEventResponse(AuditEventCreate):
    """Persisted immutable audit event."""

    id: UUID
    created_at: datetime
