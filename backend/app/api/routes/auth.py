"""Authentication routes (/api/auth)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_auth_service, get_current_user
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.permissions import RoleName, get_role_permissions
from app.core.security import JWTAuthService
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.user import (
    LoginRequest,
    PasswordChangeRequest,
    TokenResponse,
    UserResponse,
)
from app.services.audit_service import record_audit_event
from app.services.user_service import (
    InvalidPasswordError,
    PasswordPolicyError,
    authenticate_user,
    change_user_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = get_logger(__name__)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth_service: JWTAuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Authenticate a local user and issue a signed JWT access token."""
    user = authenticate_user(db, payload.email, payload.password)
    if user is None:
        record_audit_event(
            db,
            action="auth.login_failed",
            entity_type="auth",
            entity_id=payload.email.strip().lower(),
            summary="Failed login attempt.",
        )
        logger.warning(
            "Authentication failed",
            extra={"extra_data": {"email": payload.email.strip().lower()}},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    role = RoleName(user.role)
    token = auth_service.issue_token(user.id, user.email, role)
    record_audit_event(
        db,
        actor_id=user.id,
        actor_role=role,
        action="auth.login_succeeded",
        entity_type="user",
        entity_id=str(user.id),
        summary=f"User authenticated with role '{role.value}'.",
    )
    logger.info(
        "User authenticated",
        extra={"extra_data": {"user_id": str(user.id), "role": role.value}},
    )
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        role=role,
        must_change_password=bool(user.must_change_password),
    )


@router.post("/change-password", response_model=UserResponse)
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Rotate the signed-in user's password and clear first-login rotation requirement."""
    try:
        updated = change_user_password(
            db,
            user=current_user,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except InvalidPasswordError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except PasswordPolicyError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return UserResponse.model_validate(updated)


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)) -> dict[str, object]:
    """Return the authenticated user's profile and server-granted permissions."""
    role = RoleName(current_user.role)
    return {
        "user": UserResponse.model_validate(current_user),
        "permissions": sorted(p.value for p in get_role_permissions(role)),
    }
