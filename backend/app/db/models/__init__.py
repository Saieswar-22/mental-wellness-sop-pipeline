"""ORM models registry for Alembic discovery."""

from app.db.models.audit import AuditEvent
from app.db.models.setting import SystemSetting
from app.db.models.user import User

__all__ = ["AuditEvent", "SystemSetting", "User"]
