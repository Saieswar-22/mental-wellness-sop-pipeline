"""Administrator-only user management routes (/api/users)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_permissions
from app.core.permissions import Permission, RoleName
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.user import UserCreate, UserResponse, UserRoleUpdate
from app.services.user_service import (
    DuplicateEmailError,
    UserNotFoundError,
    create_user,
    list_users,
    update_user_role,
)

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserResponse])
def get_users(
    limit: int = 100,
    offset: int = 0,
    _: User = Depends(require_permissions(Permission.USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    """List system users (Administrator only)."""
    users = list_users(db, limit=limit, offset=offset)
    return [UserResponse.model_validate(u) for u in users]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def post_user(
    payload: UserCreate,
    current_user: User = Depends(require_permissions(Permission.USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Create a new user with an assigned role (Administrator only)."""
    try:
        user = create_user(
            db,
            payload,
            actor_id=current_user.id,
            actor_role=RoleName(current_user.role),
        )
    except DuplicateEmailError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    return UserResponse.model_validate(user)


@router.patch("/{user_id}", response_model=UserResponse)
def patch_user(
    user_id: UUID,
    payload: UserRoleUpdate,
    current_user: User = Depends(require_permissions(Permission.USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update a user's RBAC role or active flag (Administrator only)."""
    try:
        user = update_user_role(
            db,
            user_id,
            payload,
            actor_id=current_user.id,
            actor_role=RoleName(current_user.role),
        )
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    return UserResponse.model_validate(user)
