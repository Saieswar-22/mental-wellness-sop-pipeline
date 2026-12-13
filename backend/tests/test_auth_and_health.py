"""Tests for /health, authentication, token verification, and log redaction."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.logging import sanitize_log_data
from app.core.permissions import RoleName
from app.db.session import get_db
from app.main import create_app


def test_health_reports_app_ok_and_database_up(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["application_status"] == "ok"
    assert body["llm_provider"] == "mock"
    assert body["jurisdiction"] == "UNSPECIFIED"
    assert body["organization_type"] == "UNSPECIFIED"
    assert body["database"]["status"] == "up"
    assert body["database"]["connected"] is True
    assert body["database"]["error"] is None


def test_health_reports_database_down_separately(test_settings: Settings) -> None:
    class _BrokenSession:
        def execute(self, *_args: object, **_kwargs: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    app = create_app(test_settings)
    app.dependency_overrides[get_db] = lambda: _BrokenSession()
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as broken_client:
        response = broken_client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["application_status"] == "ok"
    assert body["database"]["status"] == "down"
    assert body["database"]["connected"] is False
    assert body["database"]["error"] == "OperationalError"


def test_login_success_and_me_for_all_roles(
    client: TestClient,
    role_users: dict[RoleName, dict[str, str]],
) -> None:
    for role, creds in role_users.items():
        login_res = client.post(
            "/api/auth/login",
            json={"email": creds["email"], "password": creds["password"]},
        )
        assert login_res.status_code == 200
        token_data = login_res.json()
        assert token_data["token_type"] == "bearer"
        assert token_data["role"] == role.value

        me_res = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token_data['access_token']}"},
        )
        assert me_res.status_code == 200
        me_data = me_res.json()
        assert me_data["user"]["email"] == creds["email"]
        assert me_data["user"]["role"] == role.value
        assert "hashed_password" not in me_data["user"]
        assert isinstance(me_data["permissions"], list)


def test_login_failure_wrong_password_and_unknown_user(
    client: TestClient,
    role_users: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
) -> None:
    admin_email = role_users[RoleName.ADMINISTRATOR]["email"]

    bad_pw = client.post(
        "/api/auth/login",
        json={"email": admin_email, "password": "WrongPassword123!"},
    )
    assert bad_pw.status_code == 401

    unknown = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.org", "password": "WrongPassword123!"},
    )
    assert unknown.status_code == 401


def test_inactive_user_cannot_login_or_use_token(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    role_users: dict[RoleName, dict[str, str]],
) -> None:
    operator = role_users[RoleName.INCIDENT_OPERATOR]
    op_login = client.post(
        "/api/auth/login",
        json={"email": operator["email"], "password": operator["password"]},
    )
    op_token = op_login.json()["access_token"]

    deactivate = client.patch(
        f"/api/users/{operator['id']}",
        headers=role_headers[RoleName.ADMINISTRATOR],
        json={"is_active": False},
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    # Existing token must be rejected once user is deactivated.
    me_res = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {op_token}"}
    )
    assert me_res.status_code == 401

    # Fresh login must also be rejected.
    relogin = client.post(
        "/api/auth/login",
        json={"email": operator["email"], "password": operator["password"]},
    )
    assert relogin.status_code == 401


def test_unauthenticated_and_invalid_tokens_rejected(
    client: TestClient,
    test_settings: Settings,
) -> None:
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt"}).status_code
        == 401
    )

    expired_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "email": "expired@example.org",
            "role": RoleName.AUDITOR.value,
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        },
        test_settings.jwt_secret_key,
        algorithm=test_settings.jwt_algorithm,
    )
    assert (
        client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
        ).status_code
        == 401
    )


def test_log_sanitization_redacts_sensitive_fields() -> None:
    payload = {
        "email": "operator.synth@example.org",
        "password": "SecretPassword123",
        "groq_api_key": "gsk_test_12345",
        "narrative_summary": "Sensitive narrative text should never be logged.",
        "nested": {"access_token": "jwt-token-value"},
    }
    sanitized = sanitize_log_data(payload)
    assert sanitized["email"] == "operator.synth@example.org"
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["groq_api_key"] == "[REDACTED]"
    assert sanitized["narrative_summary"] == "[REDACTED]"
    assert sanitized["nested"]["access_token"] == "[REDACTED]"
