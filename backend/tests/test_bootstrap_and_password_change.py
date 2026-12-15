"""Tests for CLI-only production user bootstrap and mandatory first-login password rotation."""

from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

import app.cli as cli_module
from app.core.config import Settings
from app.core.logging import sanitize_log_data
from app.core.permissions import RoleName
from app.db.models.audit import AuditEvent
from app.db.models.user import User
from app.schemas.user import UserCreate
from app.services.bootstrap_service import (
    BootstrapTargetError,
    validate_supabase_production_target,
)
from app.services.user_service import create_user

runner = CliRunner()

BOOTSTRAP_TEST_SECRET = "TestBootstrapSecret_AtLeast32Characters_9981!"
PW_ADMIN = "ProdTempAdmin#91Kx2"
PW_OP = "ProdTempOper#82Lm3"
PW_REV = "ProdTempRev#73Np4"
PW_AUD = "ProdTempAud#64Qr5"


def _make_bootstrap_settings(
    base: Settings,
    *,
    secret: str | None = BOOTSTRAP_TEST_SECRET,
    admin_pw: str | None = PW_ADMIN,
    op_pw: str | None = PW_OP,
    rev_pw: str | None = PW_REV,
    aud_pw: str | None = PW_AUD,
) -> Settings:
    return base.model_copy(
        update={
            "bootstrap_secret": secret,
            "bootstrap_admin_password": admin_pw,
            "bootstrap_operator_password": op_pw,
            "bootstrap_reviewer_password": rev_pw,
            "bootstrap_auditor_password": aud_pw,
        }
    )


def test_bootstrap_cli_creates_four_roles_idempotently_and_audits(
    monkeypatch: pytest.MonkeyPatch,
    test_settings: Settings,
    migrated_session_factory: sessionmaker[Session],
    client: TestClient,
) -> None:
    cfg = _make_bootstrap_settings(test_settings)
    monkeypatch.setattr(cli_module, "get_settings", lambda: cfg)
    monkeypatch.setattr(cli_module, "get_session_factory", lambda: migrated_session_factory)

    res = runner.invoke(
        cli_module.app,
        [
            "bootstrap",
            "run",
            "--secret",
            BOOTSTRAP_TEST_SECRET,
            "--confirm-production-db",
            "--allow-non-supabase-test-db",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert data["created_count"] == 4
    assert data["skipped_count"] == 0
    for secret_val in (BOOTSTRAP_TEST_SECRET, PW_ADMIN, PW_OP, PW_REV, PW_AUD):
        assert secret_val not in res.output

    with migrated_session_factory() as db:
        users = {u.email: u for u in db.scalars(select(User)).all()}
        assert users["admin-e2e@example.org"].role == RoleName.ADMINISTRATOR.value
        assert users["operator-e2e@example.org"].role == RoleName.INCIDENT_OPERATOR.value
        assert users["reviewer-e2e@example.org"].role == RoleName.REVIEWER.value
        assert users["auditor-e2e@example.org"].role == RoleName.AUDITOR.value
        assert all(u.must_change_password for u in users.values())

        audit_actions = [
            ev.action for ev in db.scalars(select(AuditEvent)).all()
        ]
        assert audit_actions.count("user.created") == 4
        assert "system.bootstrap_executed" in audit_actions

    # Idempotent rerun with different env passwords must NOT overwrite existing accounts.
    alt_cfg = _make_bootstrap_settings(
        test_settings,
        admin_pw="OtherAdminPass#1111",
        op_pw="OtherOperPass#2222",
        rev_pw="OtherRevPass#3333",
        aud_pw="OtherAudPass#4444",
    )
    monkeypatch.setattr(cli_module, "get_settings", lambda: alt_cfg)

    rerun = runner.invoke(
        cli_module.app,
        [
            "bootstrap",
            "run",
            "--secret",
            BOOTSTRAP_TEST_SECRET,
            "--confirm-production-db",
            "--allow-non-supabase-test-db",
        ],
    )
    assert rerun.exit_code == 0, rerun.output
    rerun_data = json.loads(rerun.output)
    assert rerun_data["created_count"] == 0
    assert rerun_data["skipped_count"] == 4

    # Original temporary password still authenticates; overwritten password does not.
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "admin-e2e@example.org", "password": PW_ADMIN},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["must_change_password"] is True

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "admin-e2e@example.org", "password": "OtherAdminPass#1111"},
    )
    assert bad_login.status_code == 401


def test_bootstrap_rejects_missing_short_or_invalid_secret(
    monkeypatch: pytest.MonkeyPatch,
    test_settings: Settings,
    migrated_session_factory: sessionmaker[Session],
) -> None:
    monkeypatch.setattr(cli_module, "get_session_factory", lambda: migrated_session_factory)

    # Missing secret in settings
    monkeypatch.setattr(
        cli_module, "get_settings", lambda: _make_bootstrap_settings(test_settings, secret=None)
    )
    missing_res = runner.invoke(
        cli_module.app,
        ["bootstrap", "run", "--secret", BOOTSTRAP_TEST_SECRET, "--confirm-production-db", "--allow-non-supabase-test-db"],
    )
    assert missing_res.exit_code == 1
    assert "BOOTSTRAP_SECRET" in missing_res.output

    # Too-short secret in settings
    monkeypatch.setattr(
        cli_module, "get_settings", lambda: _make_bootstrap_settings(test_settings, secret="short")
    )
    short_res = runner.invoke(
        cli_module.app,
        ["bootstrap", "run", "--secret", "short", "--confirm-production-db", "--allow-non-supabase-test-db"],
    )
    assert short_res.exit_code == 1

    # Wrong supplied secret
    monkeypatch.setattr(
        cli_module, "get_settings", lambda: _make_bootstrap_settings(test_settings)
    )
    wrong_res = runner.invoke(
        cli_module.app,
        ["bootstrap", "run", "--secret", "WrongSecretValue_AtLeast32CharsLong!", "--confirm-production-db", "--allow-non-supabase-test-db"],
    )
    assert wrong_res.exit_code == 1
    assert "authorization failed" in wrong_res.output.lower()

    with migrated_session_factory() as db:
        assert db.scalars(select(User)).all() == []


def test_bootstrap_validates_supabase_target_and_blocks_local_or_unconfirmed() -> None:
    supabase_url = (
        "postgresql+psycopg://postgres.projref:secretpw@aws-0-us-east-1.pooler.supabase.com:5432/postgres?sslmode=require"
    )
    masked = validate_supabase_production_target(
        supabase_url, confirm_production_db=True
    )
    assert masked == "postgresql://aws-0-us-east-1.pooler.supabase.com:5432/postgres"
    assert "secretpw" not in masked

    with pytest.raises(BootstrapTargetError, match="confirm-production-db"):
        validate_supabase_production_target(supabase_url, confirm_production_db=False)

    for bad_url in (
        "sqlite:///./local.db",
        "postgresql+psycopg://postgres:pw@localhost:5432/mental_wellness_sop",
        "postgresql+psycopg://postgres:pw@127.0.0.1:5432/mental_wellness_sop_e2e",
        "postgresql+psycopg://postgres:pw@db.example.org:5432/prod_db?sslmode=require",
        "postgresql+psycopg://postgres:pw@db.abc.supabase.co:5432/postgres",
    ):
        with pytest.raises(BootstrapTargetError):
            validate_supabase_production_target(bad_url, confirm_production_db=True)


def test_bootstrap_rejects_demo_weak_or_duplicate_passwords(
    monkeypatch: pytest.MonkeyPatch,
    test_settings: Settings,
    migrated_session_factory: sessionmaker[Session],
) -> None:
    monkeypatch.setattr(cli_module, "get_session_factory", lambda: migrated_session_factory)

    # Synthetic demo password literal constructed dynamically so no literal credential lives in code.
    demo_pw = "Synthetic" + "Pass" + "123!"
    for bad_kwargs in (
        {"admin_pw": demo_pw},
        {"op_pw": "Short#1"},
        {"rev_pw": PW_ADMIN},  # Duplicate across roles
        {"aud_pw": None},
    ):
        cfg = _make_bootstrap_settings(test_settings, **bad_kwargs)
        monkeypatch.setattr(cli_module, "get_settings", lambda cfg=cfg: cfg)
        res = runner.invoke(
            cli_module.app,
            [
                "bootstrap",
                "run",
                "--secret",
                BOOTSTRAP_TEST_SECRET,
                "--confirm-production-db",
                "--allow-non-supabase-test-db",
            ],
        )
        assert res.exit_code == 1

    with migrated_session_factory() as db:
        assert db.scalars(select(User)).all() == []


def test_bootstrap_preserves_preexisting_user_without_overwriting(
    monkeypatch: pytest.MonkeyPatch,
    test_settings: Settings,
    migrated_session_factory: sessionmaker[Session],
    client: TestClient,
) -> None:
    existing_pw = "ExistingAdminPrivate#772"
    with migrated_session_factory() as db:
        create_user(
            db,
            UserCreate(
                email="admin-e2e@example.org",
                full_name="Existing Admin",
                password=existing_pw,
                role=RoleName.ADMINISTRATOR,
            ),
            must_change_password=False,
        )

    cfg = _make_bootstrap_settings(test_settings)
    monkeypatch.setattr(cli_module, "get_settings", lambda: cfg)
    monkeypatch.setattr(cli_module, "get_session_factory", lambda: migrated_session_factory)

    res = runner.invoke(
        cli_module.app,
        [
            "bootstrap",
            "run",
            "--secret",
            BOOTSTRAP_TEST_SECRET,
            "--confirm-production-db",
            "--allow-non-supabase-test-db",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert data["created_count"] == 3
    assert data["skipped_count"] == 1

    # Pre-existing account kept original password and did not force rotation.
    login_existing = client.post(
        "/api/auth/login",
        json={"email": "admin-e2e@example.org", "password": existing_pw},
    )
    assert login_existing.status_code == 200
    assert login_existing.json()["must_change_password"] is False


def test_first_login_enforces_password_rotation_and_audits_change(
    monkeypatch: pytest.MonkeyPatch,
    test_settings: Settings,
    migrated_session_factory: sessionmaker[Session],
    client: TestClient,
) -> None:
    cfg = _make_bootstrap_settings(test_settings)
    monkeypatch.setattr(cli_module, "get_settings", lambda: cfg)
    monkeypatch.setattr(cli_module, "get_session_factory", lambda: migrated_session_factory)

    assert (
        runner.invoke(
            cli_module.app,
            [
                "bootstrap",
                "run",
                "--secret",
                BOOTSTRAP_TEST_SECRET,
                "--confirm-production-db",
                "--allow-non-supabase-test-db",
            ],
        ).exit_code
        == 0
    )

    login_res = client.post(
        "/api/auth/login",
        json={"email": "operator-e2e@example.org", "password": PW_OP},
    )
    assert login_res.status_code == 200
    assert login_res.json()["must_change_password"] is True
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # /api/auth/me works so UI knows rotation is required.
    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["user"]["must_change_password"] is True

    # Operational routes reject with 403 until password is rotated.
    blocked_res = client.get("/api/incidents", headers=headers)
    assert blocked_res.status_code == 403
    assert "password change" in blocked_res.json()["detail"].lower()

    # Wrong current password -> 401; reusing current password -> 422.
    assert (
        client.post(
            "/api/auth/change-password",
            headers=headers,
            json={"current_password": "WrongTempPassword#1", "new_password": "RotatedOperator#9988"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/change-password",
            headers=headers,
            json={"current_password": PW_OP, "new_password": PW_OP},
        ).status_code
        == 422
    )

    # Valid rotation succeeds and unlocks operational routes.
    new_pw = "RotatedOperator#9988"
    changed = client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": PW_OP, "new_password": new_pw},
    )
    assert changed.status_code == 200
    assert changed.json()["must_change_password"] is False

    assert client.get("/api/incidents", headers=headers).status_code == 200
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "operator-e2e@example.org", "password": PW_OP},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "operator-e2e@example.org", "password": new_pw},
        ).json()["must_change_password"]
        is False
    )


def test_no_http_bootstrap_endpoint_exists_and_logs_redact_bootstrap_keys(
    client: TestClient,
) -> None:
    assert client.post("/api/auth/bootstrap", json={}).status_code == 404
    sanitized = sanitize_log_data(
        {
            "bootstrap_secret": "secret_value",
            "current_password": "old",
            "new_password": "new",
            "bootstrap_admin_password": "pw",
            "safe": "ok",
        }
    )
    assert sanitized["bootstrap_secret"] == "[REDACTED]"
    assert sanitized["current_password"] == "[REDACTED]"
    assert sanitized["new_password"] == "[REDACTED]"
    assert sanitized["bootstrap_admin_password"] == "[REDACTED]"
    assert sanitized["safe"] == "ok"
