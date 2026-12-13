"""Authentication primitives behind a provider-replaceable interface.

Local password hashing and JWT tokens implement the Phase 1 authentication
adapter without coupling authorization logic to a specific IdP (OD-004).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional, Protocol
from uuid import UUID

import bcrypt
from jose import JWTError, jwt

from app.core.config import Settings, get_settings
from app.core.permissions import RoleName


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Identity extracted from a verified token or external IdP."""

    user_id: UUID
    email: str
    role: RoleName


class AuthTokenService(Protocol):
    """Interface for issuing and verifying authentication tokens."""

    def issue_token(self, user_id: UUID, email: str, role: RoleName) -> str: ...

    def verify_token(self, token: str) -> AuthenticatedPrincipal: ...


class AuthenticationError(Exception):
    """Raised when credentials or tokens cannot be verified."""


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    if not plain_password or len(plain_password.encode("utf-8")) > 72:
        raise ValueError("Password must be between 1 and 72 UTF-8 bytes.")
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except ValueError:
        return False


class JWTAuthService:
    """Local JWT token issuer and verifier."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or get_settings()

    def issue_token(self, user_id: UUID, email: str, role: RoleName) -> str:
        """Create a signed JWT access token."""
        now = datetime.now(timezone.utc)
        expires = now + timedelta(minutes=self._settings.access_token_expire_minutes)
        payload = {
            "sub": str(user_id),
            "email": email,
            "role": role.value,
            "iat": int(now.timestamp()),
            "exp": int(expires.timestamp()),
        }
        return jwt.encode(
            payload,
            self._settings.jwt_secret_key,
            algorithm=self._settings.jwt_algorithm,
        )

    def verify_token(self, token: str) -> AuthenticatedPrincipal:
        """Decode and validate a JWT access token."""
        try:
            payload = jwt.decode(
                token,
                self._settings.jwt_secret_key,
                algorithms=[self._settings.jwt_algorithm],
            )
            sub = payload.get("sub")
            email = payload.get("email")
            role_raw = payload.get("role")
            if not sub or not email or not role_raw:
                raise AuthenticationError("Token missing required claims.")
            return AuthenticatedPrincipal(
                user_id=UUID(sub),
                email=str(email),
                role=RoleName(str(role_raw)),
            )
        except (JWTError, ValueError) as exc:
            raise AuthenticationError("Invalid or expired authentication token.") from exc
