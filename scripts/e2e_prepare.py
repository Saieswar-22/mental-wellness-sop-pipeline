"""Reset the dedicated PostgreSQL E2E database, apply Alembic migrations, and seed 4 synthetic users."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

E2E_DB_NAME = os.environ.get("E2E_DB_NAME", "mental_wellness_sop_e2e")
if not re.fullmatch(r"[A-Za-z0-9_]+", E2E_DB_NAME):
    raise ValueError(f"Invalid E2E_DB_NAME identifier: {E2E_DB_NAME!r}")
PG_ADMIN_URL = os.environ.get(
    "E2E_PG_ADMIN_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/postgres",
)
E2E_DATABASE_URL = os.environ.get(
    "E2E_DATABASE_URL",
    f"postgresql+psycopg://postgres:postgres@localhost:5432/{E2E_DB_NAME}",
)
E2E_FAISS_DIR = BACKEND_DIR / "data" / "e2e_faiss_index"
E2E_STORAGE_DIR = BACKEND_DIR / "data" / "e2e_storage"

E2E_PASSWORD = os.environ.get("E2E_SYNTHETIC_PASSWORD", "SyntheticPass123!")

E2E_USERS = (
    ("admin-e2e@example.org", "E2E Administrator", "administrator"),
    ("operator-e2e@example.org", "E2E Incident Operator", "incident_operator"),
    ("reviewer-e2e@example.org", "E2E Reviewer", "reviewer"),
    ("auditor-e2e@example.org", "E2E Auditor", "auditor"),
)


def recreate_e2e_database() -> None:
    from sqlalchemy import create_engine, text

    admin_engine = create_engine(PG_ADMIN_URL, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :db_name AND pid <> pg_backend_pid()"
                ),
                {"db_name": E2E_DB_NAME},
            )
            conn.execute(text(f'DROP DATABASE IF EXISTS "{E2E_DB_NAME}"'))
            conn.execute(text(f'CREATE DATABASE "{E2E_DB_NAME}"'))
    finally:
        admin_engine.dispose()


def run_alembic_migrations() -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = E2E_DATABASE_URL
    python_exe = str(BACKEND_DIR / ".venv" / "Scripts" / "python.exe")
    if not Path(python_exe).exists():
        python_exe = sys.executable
    subprocess.run(
        [python_exe, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        check=True,
    )


def seed_synthetic_users() -> None:
    os.environ["DATABASE_URL"] = E2E_DATABASE_URL
    from app.core.config import get_settings
    from app.core.permissions import RoleName
    from app.db.session import get_engine, get_session_factory
    from app.schemas.user import UserCreate
    from app.services.user_service import create_user

    get_settings.cache_clear()
    get_engine.cache_clear()

    factory = get_session_factory()
    with factory() as db:
        for email, full_name, role in E2E_USERS:
            create_user(
                db,
                UserCreate(
                    email=email,
                    full_name=full_name,
                    password=E2E_PASSWORD,
                    role=RoleName(role),
                ),
                actor_role=RoleName.ADMINISTRATOR,
            )


def reset_e2e_storage() -> None:
    for path in (E2E_FAISS_DIR, E2E_STORAGE_DIR):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)


def main() -> None:
    reset_e2e_storage()
    recreate_e2e_database()
    run_alembic_migrations()
    seed_synthetic_users()
    print(f"Prepared clean E2E PostgreSQL database '{E2E_DB_NAME}' with 4 synthetic users.")


if __name__ == "__main__":
    main()
