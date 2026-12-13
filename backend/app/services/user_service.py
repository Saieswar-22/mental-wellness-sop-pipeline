"""User management and local authentication service."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import RoleName
from app.core.security import hash_password, verify_password
from app.db.models.user import User
from app.schemas.user import UserCreate, UserRoleUpdate
from app.services.audit_service import record_audit_event


class DuplicateEmailError(ValueError):
    """Raised when attempting to register an already-used email."""


class UserNotFoundError(LookupError):
    """Raised when a user record does not exist."""


def get_user_by_id(db: Session, user_id: UUID) -> Optional[User]:
    """Fetch a user by UUID."""
    return db.get(User, user_id)


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Fetch a user by normalized lowercase email."""
    stmt = select(User).where(User.email == email.strip().lower())
    return db.scalar(stmt)


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    """Validate credentials for an active user."""
    user = get_user_by_email(db, email)
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def list_users(db: Session, *, limit: int = 100, offset: int = 0) -> list[User]:
    """List users ordered by creation timestamp."""
    stmt = select(User).order_by(User.created_at.asc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def create_user(
    db: Session,
    payload: UserCreate,
    *,
    actor_id: Optional[UUID] = None,
    actor_role: Optional[RoleName] = None,
) -> User:
    """Create a new user account with a hashed password and audit record."""
    normalized_email = payload.email.strip().lower()
    if get_user_by_email(db, normalized_email) is not None:
        raise DuplicateEmailError(f"Email '{normalized_email}' is already registered.")

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role.value,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="user.created",
        entity_type="user",
        entity_id=str(user.id),
        summary=f"Created user account with role '{user.role}'.",
        after_state={"email": user.email, "role": user.role, "is_active": user.is_active},
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return user


def update_user_role(
    db: Session,
    target_user_id: UUID,
    payload: UserRoleUpdate,
    *,
    actor_id: UUID,
    actor_role: RoleName,
) -> User:
    """Update a user's RBAC role or active status."""
    user = get_user_by_id(db, target_user_id)
    if user is None:
        raise UserNotFoundError("User not found.")

    before = {"role": user.role, "is_active": user.is_active}
    if payload.role is not None:
        user.role = payload.role.value
    if payload.is_active is not None:
        user.is_active = payload.is_active

    after = {"role": user.role, "is_active": user.is_active}
    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="user.updated",
        entity_type="user",
        entity_id=str(user.id),
        summary=f"Updated user role/status for {user.email}.",
        before_state=before,
        after_state=after,
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return user
