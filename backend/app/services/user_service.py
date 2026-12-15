"""User management and local authentication service."""

from __future__ import annotations

import hashlib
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


class InvalidPasswordError(PermissionError):
    """Raised when the supplied current password fails verification."""


class PasswordPolicyError(ValueError):
    """Raised when a new or bootstrap password violates security requirements."""


_FORBIDDEN_DEMO_PASSWORD_SHA256 = (
    "6edbce76e28e4a941ca84bd686a08e836829ad819f8e1caef204d50e8501ac58"
)


def validate_strong_password(password: str, *, label: str = "Password") -> str:
    """Enforce length, complexity, and synthetic-demo rejection without logging secrets."""
    if not password:
        raise PasswordPolicyError(f"{label} must be provided.")
    raw_bytes = password.encode("utf-8")
    if len(raw_bytes) < 12 or len(raw_bytes) > 72:
        raise PasswordPolicyError(
            f"{label} must be between 12 characters and 72 UTF-8 bytes."
        )
    if hashlib.sha256(raw_bytes).hexdigest() == _FORBIDDEN_DEMO_PASSWORD_SHA256:
        raise PasswordPolicyError(
            f"{label} cannot use the publicly documented synthetic demonstration password."
        )
    classes = sum(
        [
            any(ch.islower() for ch in password),
            any(ch.isupper() for ch in password),
            any(ch.isdigit() for ch in password),
            any(not ch.isalnum() for ch in password),
        ]
    )
    if classes < 3:
        raise PasswordPolicyError(
            f"{label} must include at least three of: lowercase, uppercase, digit, symbol."
        )
    return password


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
    must_change_password: bool = False,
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
        must_change_password=must_change_password,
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
        after_state={
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "must_change_password": user.must_change_password,
        },
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return user


def change_user_password(
    db: Session,
    *,
    user: User,
    current_password: str,
    new_password: str,
) -> User:
    """Verify current password, enforce strong new password, and clear rotation flag."""
    if not verify_password(current_password, user.hashed_password):
        raise InvalidPasswordError("Current password is incorrect.")

    validate_strong_password(new_password, label="New password")
    if verify_password(new_password, user.hashed_password):
        raise PasswordPolicyError(
            "New password must differ from your current temporary password."
        )

    was_required = bool(user.must_change_password)
    user.hashed_password = hash_password(new_password)
    user.must_change_password = False
    record_audit_event(
        db,
        actor_id=user.id,
        actor_role=RoleName(user.role),
        action="auth.password_changed",
        entity_type="user",
        entity_id=str(user.id),
        summary=f"User {user.email} rotated password.",
        before_state={"must_change_password": was_required},
        after_state={"must_change_password": False},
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
