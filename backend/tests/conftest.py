"""Pytest fixtures for Phase 1 API, RBAC, and database tests."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.permissions import RoleName
from app.db.session import get_db
from app.main import create_app
from app.schemas.user import UserCreate
from app.services.user_service import create_user

BACKEND_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def test_db_url(tmp_path: Path) -> str:
    """Provide an isolated temporary SQLite database migrated via Alembic."""
    db_path = tmp_path / "phase1_test.db"
    return f"sqlite:///{db_path.as_posix()}"


@pytest.fixture()
def migrated_session_factory(test_db_url: str) -> sessionmaker[Session]:
    """Run Alembic migrations on an isolated test database and return a sessionmaker."""
    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", test_db_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(
        test_db_url,
        connect_args={"check_same_thread": False},
    )
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


@pytest.fixture()
def db_session(
    migrated_session_factory: sessionmaker[Session],
) -> Generator[Session, None, None]:
    """Yield a clean database session for service/DB tests."""
    session = migrated_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def test_settings(test_db_url: str, tmp_path: Path) -> Settings:
    """Test settings using mock provider, isolated test DB, and isolated storage."""
    return Settings(
        app_env="test",
        database_url=test_db_url,
        jwt_secret_key="test-only-secret-key-at-least-32-chars",
        access_token_expire_minutes=30,
        llm_provider="mock",
        groq_api_key=None,
        log_level="WARNING",
        local_storage_path=str(tmp_path / "storage"),
        faiss_index_path=str(tmp_path / "faiss_index"),
        rag_auto_sync_on_publish=False,
    )


@pytest.fixture()
def client(
    migrated_session_factory: sessionmaker[Session],
    test_settings: Settings,
) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to isolated migrated DB and test settings."""
    app = create_app(test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        session = migrated_session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def role_users(
    migrated_session_factory: sessionmaker[Session],
) -> dict[RoleName, dict[str, str]]:
    """Seed one synthetic active user per RBAC role."""
    fixtures = {
        RoleName.ADMINISTRATOR: (
            "admin.synth@example.org",
            "Synthetic Admin",
            "AdminPass123!",
        ),
        RoleName.INCIDENT_OPERATOR: (
            "operator.synth@example.org",
            "Synthetic Operator",
            "OperatorPass123!",
        ),
        RoleName.REVIEWER: (
            "reviewer.synth@example.org",
            "Synthetic Reviewer",
            "ReviewerPass123!",
        ),
        RoleName.AUDITOR: (
            "auditor.synth@example.org",
            "Synthetic Auditor",
            "AuditorPass123!",
        ),
    }

    session = migrated_session_factory()
    created: dict[RoleName, dict[str, str]] = {}
    try:
        for role, (email, full_name, password) in fixtures.items():
            user = create_user(
                session,
                UserCreate(
                    email=email,
                    full_name=full_name,
                    password=password,
                    role=role,
                ),
            )
            created[role] = {
                "id": str(user.id),
                "email": email,
                "password": password,
                "role": role.value,
            }
    finally:
        session.close()
    return created


@pytest.fixture()
def role_headers(
    client: TestClient,
    role_users: dict[RoleName, dict[str, str]],
) -> dict[RoleName, dict[str, str]]:
    """Authenticate each synthetic role user and return Bearer headers."""
    headers: dict[RoleName, dict[str, str]] = {}
    for role, creds in role_users.items():
        response = client.post(
            "/api/auth/login",
            json={"email": creds["email"], "password": creds["password"]},
        )
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        headers[role] = {"Authorization": f"Bearer {token}"}
    return headers
