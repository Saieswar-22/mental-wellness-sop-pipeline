"""Configurable system settings service."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import RoleName
from app.db.models.setting import SystemSetting
from app.schemas.setting import SystemSettingUpdate
from app.services.audit_service import record_audit_event


def list_settings(db: Session) -> list[SystemSetting]:
    """Return all persisted system settings ordered by key."""
    return list(db.scalars(select(SystemSetting).order_by(SystemSetting.key.asc())).all())


def upsert_setting(
    db: Session,
    key: str,
    payload: SystemSettingUpdate,
    *,
    actor_id: UUID,
    actor_role: RoleName,
) -> SystemSetting:
    """Create or update a configurable system setting with audit logging."""
    normalized_key = key.strip().lower()
    existing = db.get(SystemSetting, normalized_key)
    before = {"value": existing.value} if existing is not None else None

    if existing is None:
        setting = SystemSetting(
            key=normalized_key,
            value=payload.value,
            description=payload.description,
            updated_by_id=actor_id,
        )
        db.add(setting)
    else:
        existing.value = payload.value
        if payload.description is not None:
            existing.description = payload.description
        existing.updated_by_id = actor_id
        setting = existing

    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="setting.upserted",
        entity_type="system_setting",
        entity_id=normalized_key,
        summary=f"Updated system setting '{normalized_key}'.",
        before_state=before,
        after_state={"value": payload.value},
        commit=False,
    )
    db.commit()
    db.refresh(setting)
    return setting
