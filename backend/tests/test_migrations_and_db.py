"""Database operations, Alembic migration, and PostgreSQL integration tests."""

from __future__ import annotations

import io
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from app.core.permissions import RoleName
from app.services.audit_service import list_audit_events

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def test_alembic_upgrade_and_downgrade_roundtrip(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'mig_test.db').as_posix()}"
    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    assert {
        "users",
        "audit_events",
        "system_settings",
        "workflow_runs",
        "agent_executions",
        "agent_outputs",
        "sops",
        "sop_versions",
        "sop_sections",
        "sop_references",
        "sop_approvals",
        "sop_index_jobs",
        "sop_chunks",
        "retrieved_chunks",
        "incidents",
        "proposed_responses",
        "human_reviews",
        "alembic_version",
    }.issubset(tables)

    command.downgrade(alembic_cfg, "base")
    tables_after_downgrade = set(inspect(engine).get_table_names())
    assert "users" not in tables_after_downgrade
    assert "audit_events" not in tables_after_downgrade
    assert "system_settings" not in tables_after_downgrade
    assert "workflow_runs" not in tables_after_downgrade
    assert "agent_executions" not in tables_after_downgrade
    assert "agent_outputs" not in tables_after_downgrade
    assert "sops" not in tables_after_downgrade
    assert "sop_versions" not in tables_after_downgrade
    assert "sop_sections" not in tables_after_downgrade
    assert "sop_references" not in tables_after_downgrade
    assert "sop_approvals" not in tables_after_downgrade
    assert "sop_index_jobs" not in tables_after_downgrade
    assert "sop_chunks" not in tables_after_downgrade
    assert "retrieved_chunks" not in tables_after_downgrade
    assert "incidents" not in tables_after_downgrade
    assert "proposed_responses" not in tables_after_downgrade
    assert "human_reviews" not in tables_after_downgrade

    command.upgrade(alembic_cfg, "head")
    assert {
        "users",
        "workflow_runs",
        "agent_executions",
        "agent_outputs",
        "sops",
        "sop_versions",
        "sop_sections",
        "sop_references",
        "sop_approvals",
        "sop_index_jobs",
        "sop_chunks",
        "retrieved_chunks",
        "incidents",
        "proposed_responses",
        "human_reviews",
    }.issubset(
        set(inspect(engine).get_table_names())
    )


def test_alembic_generates_postgresql_ddl_offline(capsys: pytest.CaptureFixture[str]) -> None:
    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop",
    )

    command.upgrade(alembic_cfg, "head", sql=True)
    sql_text = capsys.readouterr().out
    assert "CREATE TABLE users" in sql_text
    assert "CREATE TABLE audit_events" in sql_text
    assert "CREATE TABLE system_settings" in sql_text
    assert "CREATE TABLE workflow_runs" in sql_text
    assert "CREATE TABLE agent_executions" in sql_text
    assert "CREATE TABLE agent_outputs" in sql_text
    assert "CREATE TABLE sops" in sql_text
    assert "CREATE TABLE sop_versions" in sql_text
    assert "CREATE TABLE sop_sections" in sql_text
    assert "CREATE TABLE sop_references" in sql_text
    assert "CREATE TABLE sop_approvals" in sql_text
    assert "CREATE TABLE sop_index_jobs" in sql_text
    assert "CREATE TABLE sop_chunks" in sql_text
    assert "CREATE TABLE retrieved_chunks" in sql_text
    assert "CREATE TABLE incidents" in sql_text
    assert "CREATE TABLE proposed_responses" in sql_text
    assert "CREATE TABLE human_reviews" in sql_text


def test_admin_user_creation_and_audit_trail_persistence(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory,
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]

    create_res = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "email": "new.operator@example.org",
            "full_name": "New Synthetic Operator",
            "password": "StrongPassword123!",
            "role": "incident_operator",
        },
    )
    assert create_res.status_code == 201
    created_user = create_res.json()
    assert created_user["email"] == "new.operator@example.org"

    # Duplicate email returns 409 Conflict.
    dup_res = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "email": "new.operator@example.org",
            "full_name": "Duplicate",
            "password": "StrongPassword123!",
            "role": "incident_operator",
        },
    )
    assert dup_res.status_code == 409

    # Role update persists and records audit event.
    patch_res = client.patch(
        f"/api/users/{created_user['id']}",
        headers=admin_headers,
        json={"role": "reviewer"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["role"] == "reviewer"

    audit_res = client.get("/api/audit", headers=role_headers[RoleName.AUDITOR])
    assert audit_res.status_code == 200
    actions = [ev["action"] for ev in audit_res.json()]
    assert "user.created" in actions
    assert "user.updated" in actions

    with migrated_session_factory() as session:
        events = list_audit_events(session, action="user.updated")
        assert len(events) >= 1
        assert events[0].before_state == {"role": "incident_operator", "is_active": True}
        assert events[0].after_state == {"role": "reviewer", "is_active": True}


def test_postgres_live_migration_and_connectivity() -> None:
    """Optional live PostgreSQL integration test when TEST_POSTGRES_URL is set."""
    pg_url = os.getenv("TEST_POSTGRES_URL")
    if not pg_url:
        pytest.skip("TEST_POSTGRES_URL not set; skipping live PostgreSQL integration test.")

    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", pg_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(pg_url)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar() == 1
    assert {
        "users",
        "audit_events",
        "system_settings",
        "workflow_runs",
        "agent_executions",
        "agent_outputs",
        "sops",
        "sop_versions",
        "sop_sections",
        "sop_references",
        "sop_approvals",
        "sop_index_jobs",
        "sop_chunks",
        "retrieved_chunks",
        "incidents",
        "proposed_responses",
        "human_reviews",
    }.issubset(
        set(inspect(engine).get_table_names())
    )
