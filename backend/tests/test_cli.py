"""Tests for the Typer CLI (`mw-sop`) commands, RBAC, and secret hygiene."""

from __future__ import annotations

import json
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

import app.cli as cli_module
from app.core.config import Settings
from app.core.permissions import RoleName
from app.db.models.user import User
from app.schemas.sop import SOPApprovalAction, SOPCreate, SOPSectionData, STANDARD_SOP_SECTIONS
from app.schemas.workflow import SOPStatus
from app.services.sop_service import create_sop, transition_sop_lifecycle, update_version_sections

runner = CliRunner()


def _parse_json_output(output: str) -> dict[str, object]:
    """Extract trailing JSON payload even when ML model loaders emit stderr bars."""
    idx = output.find("{")
    assert idx != -1, f"Expected JSON object in CLI output: {output!r}"
    return json.loads(output[idx:])


@pytest.fixture(autouse=True)
def _wire_cli_to_test_db(
    monkeypatch: pytest.MonkeyPatch,
    test_settings: Settings,
    migrated_session_factory: sessionmaker[Session],
) -> None:
    monkeypatch.setattr(cli_module, "get_settings", lambda: test_settings)
    monkeypatch.setattr(cli_module, "get_session_factory", lambda: migrated_session_factory)


def _publish_synthetic_sop(session: Session, admin_id: UUID) -> None:
    admin = session.get(User, admin_id)
    assert admin is not None
    v = create_sop(
        session,
        SOPCreate(
            sop_code="MW-901",
            title="CLI Synthetic Coordination SOP",
            owner_department="Wellness Ops",
        ),
        actor=admin,
    )
    sections = [
        SOPSectionData(
            section_number=idx + 1,
            title=title,
            content=f"Duty supervisor outreach and procedural guidance for {title}.",
        )
        for idx, title in enumerate(STANDARD_SOP_SECTIONS)
    ]
    update_version_sections(session, v.id, sections, actor=admin)
    transition_sop_lifecycle(
        session,
        "MW-901",
        SOPApprovalAction(target_status=SOPStatus.REVIEW, comment="CLI review"),
        expected_targets=(SOPStatus.REVIEW,),
        actor=admin,
    )
    transition_sop_lifecycle(
        session,
        "MW-901",
        SOPApprovalAction(target_status=SOPStatus.APPROVED, comment="CLI approve"),
        expected_targets=(SOPStatus.APPROVED,),
        actor=admin,
    )
    transition_sop_lifecycle(
        session,
        "MW-901",
        SOPApprovalAction(target_status=SOPStatus.PUBLISHED, comment="CLI publish"),
        expected_targets=(SOPStatus.PUBLISHED,),
        actor=admin,
    )


def test_cli_version_and_health_expose_no_secrets(test_settings: Settings) -> None:
    ver_res = runner.invoke(cli_module.app, ["version"])
    assert ver_res.exit_code == 0, ver_res.output
    ver_data = json.loads(ver_res.output)
    assert ver_data["version"] == cli_module.APP_VERSION
    assert ver_data["llm_provider"] == "mock"
    assert test_settings.jwt_secret_key not in ver_res.output

    health_res = runner.invoke(cli_module.app, ["health"])
    assert health_res.exit_code == 0, health_res.output
    health_data = json.loads(health_res.output)
    assert health_data["application_status"] == "ok"
    assert health_data["database"]["connected"] is True


def test_cli_db_status_and_migrate_authorization(
    role_users: dict[RoleName, dict[str, str]],
) -> None:
    status_res = runner.invoke(cli_module.app, ["db", "status"])
    assert status_res.exit_code == 0, status_res.output
    status_data = json.loads(status_res.output)
    assert status_data["connected"] is True
    assert status_data["up_to_date"] is True

    # Non-admin operator denied from db migrate
    op = role_users[RoleName.INCIDENT_OPERATOR]
    denied = runner.invoke(
        cli_module.app,
        ["db", "migrate", "--yes", "--email", op["email"], "--password", op["password"]],
    )
    assert denied.exit_code == 1
    assert "Authorization error" in denied.output

    # Admin authorized for db migrate
    admin = role_users[RoleName.ADMINISTRATOR]
    allowed = runner.invoke(
        cli_module.app,
        ["db", "migrate", "--yes", "--email", admin["email"], "--password", admin["password"]],
    )
    assert allowed.exit_code == 0, allowed.output
    assert "head" in allowed.output


def test_cli_rag_lifecycle_and_rbac_enforcement(
    role_users: dict[RoleName, dict[str, str]],
    db_session: Session,
) -> None:
    admin = role_users[RoleName.ADMINISTRATOR]
    op = role_users[RoleName.INCIDENT_OPERATOR]
    _publish_synthetic_sop(db_session, UUID(admin["id"]))

    # Operator blocked from RAG commands
    op_res = runner.invoke(
        cli_module.app,
        ["rag", "status", "--email", op["email"], "--password", op["password"]],
    )
    assert op_res.exit_code == 1
    assert "Authorization error" in op_res.output

    # Bad password blocked
    bad_auth = runner.invoke(
        cli_module.app,
        ["rag", "status", "--email", admin["email"], "--password", "WrongPass999!"],
    )
    assert bad_auth.exit_code == 1
    assert "Authentication failed" in bad_auth.output

    # Admin indexes, rebuilds, checks status, and verifies integrity
    idx_res = runner.invoke(
        cli_module.app,
        ["rag", "index", "--email", admin["email"], "--password", admin["password"]],
    )
    assert idx_res.exit_code == 0, idx_res.output
    assert _parse_json_output(idx_res.output)["chunk_count"] == 14

    rebuild_res = runner.invoke(
        cli_module.app,
        ["rag", "rebuild", "--email", admin["email"], "--password", admin["password"]],
    )
    assert rebuild_res.exit_code == 0, rebuild_res.output
    assert _parse_json_output(rebuild_res.output)["status"] == "completed"

    status_res = runner.invoke(
        cli_module.app,
        ["rag", "status", "--email", admin["email"], "--password", admin["password"]],
    )
    assert status_res.exit_code == 0, status_res.output
    assert _parse_json_output(status_res.output)["active_chunk_count"] == 14

    verify_res = runner.invoke(
        cli_module.app,
        ["rag", "verify", "--email", admin["email"], "--password", admin["password"]],
    )
    assert verify_res.exit_code == 0, verify_res.output
    assert _parse_json_output(verify_res.output)["healthy"] is True


def test_cli_workflow_run_synthetic_supports_mock_and_enforces_rbac(
    role_users: dict[RoleName, dict[str, str]],
) -> None:
    op = role_users[RoleName.INCIDENT_OPERATOR]
    auditor = role_users[RoleName.AUDITOR]

    # Auditor lacks incident:run_workflow
    denied = runner.invoke(
        cli_module.app,
        ["workflow", "run-synthetic", "--email", auditor["email"], "--password", auditor["password"]],
    )
    assert denied.exit_code == 1
    assert "Authorization error" in denied.output

    # Operator executes offline mock synthetic workflow cleanly
    ok = runner.invoke(
        cli_module.app,
        [
            "workflow",
            "run-synthetic",
            "--scenario",
            "complete",
            "--provider",
            "mock",
            "--email",
            op["email"],
            "--password",
            op["password"],
        ],
    )
    assert ok.exit_code == 0, ok.output
    body = json.loads(ok.output)
    assert body["provider"] == "mock"
    assert body["is_simulated"] is True
    assert body["final_status"] == "awaiting_human_review"
    assert len(body["executions"]) == 5


def test_production_settings_reject_placeholder_secret_and_wildcard_cors() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(app_env="production", jwt_secret_key="CHANGE_ME_LOCAL_DEV_ONLY")

    with pytest.raises(ValueError, match="CORS"):
        Settings(
            app_env="production",
            jwt_secret_key="prod-secret-at-least-32-characters-long",
            cors_origins=["*"],
        )
