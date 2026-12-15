"""Authentication and server-side RBAC dependencies for FastAPI routes."""

from __future__ import annotations

from typing import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.permissions import Permission, RoleName, has_all_permissions
from app.core.security import AuthenticationError, JWTAuthService
from app.db.models.user import User
from app.db.session import get_db
from app.services.user_service import get_user_by_id

_bearer_scheme = HTTPBearer(auto_error=False)


def get_auth_service(settings: Settings = Depends(get_settings)) -> JWTAuthService:
    """Return the configured authentication token service."""
    return JWTAuthService(settings=settings)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    auth_service: JWTAuthService = Depends(get_auth_service),
) -> User:
    """Authenticate Bearer JWT and return the active database User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        principal = auth_service.verify_token(credentials.credentials)
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = get_user_by_id(db, principal.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or does not exist.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_permissions(*required: Permission) -> Callable[[User], User]:
    """Build a FastAPI dependency that enforces server-side RBAC permissions."""

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.must_change_password:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Password change is required on first login before accessing this resource.",
            )
        try:
            role = RoleName(current_user.role)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User has an unrecognized role.",
            ) from exc

        if not has_all_permissions(role, required):
            missing = ", ".join(p.value for p in required)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions for role '{role.value}'. Required: {missing}.",
            )
        return current_user

    return _dependency
