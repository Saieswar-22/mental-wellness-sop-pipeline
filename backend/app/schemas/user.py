"""Authentication and user account schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import EmailStr, Field

from app.core.permissions import RoleName
from app.schemas.common import BaseSchema


class LoginRequest(BaseSchema):
    """User credentials for local token authentication."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)


class TokenResponse(BaseSchema):
    """Bearer access token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    role: RoleName
    must_change_password: bool = False


class PasswordChangeRequest(BaseSchema):
    """Authenticated user password rotation payload."""

    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=12, max_length=72)


class UserCreate(BaseSchema):
    """Administrator payload to create a user account."""

    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=200)
    password: str = Field(..., min_length=8, max_length=72)
    role: RoleName


class UserRoleUpdate(BaseSchema):
    """Administrator payload to update a user's role or active state."""

    role: Optional[RoleName] = None
    is_active: Optional[bool] = None


class UserResponse(BaseSchema):
    """Public user profile returned by API endpoints (never exposes password hash)."""

    id: UUID
    email: EmailStr
    full_name: str
    role: RoleName
    is_active: bool
    must_change_password: bool = False
    created_at: datetime
    updated_at: datetime


class BootstrapUserResult(BaseSchema):
    """Non-secret outcome summary for one bootstrapped account."""

    email: EmailStr
    full_name: str
    role: RoleName
    status: Literal["created", "skipped_existing"]
    must_change_password: bool


class BootstrapRunSummary(BaseSchema):
    """Non-secret summary returned by the one-time CLI user bootstrap."""

    target_database: str
    created_count: int
    skipped_count: int
    users: list[BootstrapUserResult]
