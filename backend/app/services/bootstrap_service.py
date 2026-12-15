"""Idempotent CLI-only production user bootstrap service."""

from __future__ import annotations

import hmac
from typing import Optional

from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.logging import get_logger
from app.core.permissions import RoleName
from app.schemas.user import (
    BootstrapRunSummary,
    BootstrapUserResult,
    UserCreate,
)
from app.services.audit_service import record_audit_event
from app.services.user_service import (
    PasswordPolicyError,
    create_user,
    get_user_by_email,
    validate_strong_password,
)

logger = get_logger(__name__)

MIN_BOOTSTRAP_SECRET_LENGTH = 32

_LOCAL_OR_TEST_HOSTS = frozenset(
    {"localhost", "127.0.0.1", "::1", "0.0.0.0", "postgres"}
)
_LOCAL_OR_TEST_DB_NAMES = frozenset(
    {"mental_wellness_sop", "mental_wellness_sop_e2e", "test"}
)

PRODUCTION_BOOTSTRAP_ACCOUNTS: tuple[tuple[str, str, RoleName, str], ...] = (
    (
        "admin-e2e@example.org",
        "System Administrator",
        RoleName.ADMINISTRATOR,
        "bootstrap_admin_password",
    ),
    (
        "operator-e2e@example.org",
        "Incident Operator",
        RoleName.INCIDENT_OPERATOR,
        "bootstrap_operator_password",
    ),
    (
        "reviewer-e2e@example.org",
        "Human Reviewer",
        RoleName.REVIEWER,
        "bootstrap_reviewer_password",
    ),
    (
        "auditor-e2e@example.org",
        "Compliance Auditor",
        RoleName.AUDITOR,
        "bootstrap_auditor_password",
    ),
)


class BootstrapAuthorizationError(PermissionError):
    """Raised when BOOTSTRAP_SECRET is missing, weak, or invalid."""


class BootstrapTargetError(ValueError):
    """Raised when target database fails production Supabase/TLS confirmation checks."""


def validate_bootstrap_secret(
    supplied_secret: Optional[str],
    configured_secret: Optional[str],
) -> None:
    """Validate BOOTSTRAP_SECRET using constant-time comparison without logging values."""
    configured = (configured_secret or "").strip()
    supplied = (supplied_secret or "").strip()
    if len(configured) < MIN_BOOTSTRAP_SECRET_LENGTH:
        raise BootstrapAuthorizationError(
            "BOOTSTRAP_SECRET must be configured in environment with at least 32 characters."
        )
    if not supplied or not hmac.compare_digest(
        supplied.encode("utf-8"), configured.encode("utf-8")
    ):
        raise BootstrapAuthorizationError(
            "Bootstrap authorization failed: invalid or missing BOOTSTRAP_SECRET."
        )


def validate_supabase_production_target(
    database_url: str,
    *,
    confirm_production_db: bool,
    allow_non_supabase_override: bool = False,
) -> str:
    """Ensure bootstrap targets an explicitly confirmed Supabase PostgreSQL DB over TLS."""
    if not confirm_production_db:
        raise BootstrapTargetError(
            "Explicit production confirmation flag (--confirm-production-db) is required."
        )

    url = make_url(database_url)
    backend = url.get_backend_name().lower()
    host = (url.host or "").strip().lower()
    db_name = (url.database or "").strip()
    sslmode = str(url.query.get("sslmode", "")).strip().lower()

    if not allow_non_supabase_override:
        if backend != "postgresql":
            raise BootstrapTargetError(
                f"Production bootstrap requires PostgreSQL, refusing backend '{backend}'."
            )
        if not host or host in _LOCAL_OR_TEST_HOSTS:
            raise BootstrapTargetError(
                f"Refusing to run production bootstrap against local/test host '{host or 'unspecified'}'."
            )
        if db_name.lower() in _LOCAL_OR_TEST_DB_NAMES:
            raise BootstrapTargetError(
                f"Refusing to run production bootstrap against local/test database '{db_name}'."
            )
        if not (
            host.endswith(".supabase.co")
            or host.endswith(".supabase.com")
        ):
            raise BootstrapTargetError(
                f"Target host '{host}' does not match a Supabase PostgreSQL endpoint (*.supabase.co / *.supabase.com)."
            )
        if sslmode not in {"require", "verify-ca", "verify-full"}:
            raise BootstrapTargetError(
                "Supabase PostgreSQL bootstrap requires TLS (sslmode=require, verify-ca, or verify-full)."
            )

    port = url.port or (5432 if backend == "postgresql" else None)
    port_suffix = f":{port}" if port else ""
    host_display = host or "local"
    return f"{backend}://{host_display}{port_suffix}/{db_name}"


def validate_bootstrap_passwords(settings: Settings) -> dict[str, str]:
    """Validate all four environment-supplied initial passwords without exposing them."""
    resolved: dict[str, str] = {}
    seen_passwords: set[str] = set()

    for email, _full_name, role, attr_name in PRODUCTION_BOOTSTRAP_ACCOUNTS:
        raw_val = getattr(settings, attr_name, None)
        if not isinstance(raw_val, str) or not raw_val:
            env_name = attr_name.upper()
            raise PasswordPolicyError(
                f"Missing required environment variable {env_name} for {role.value} ({email})."
            )
        validate_strong_password(raw_val, label=attr_name.upper())
        if raw_val in seen_passwords:
            raise PasswordPolicyError(
                "Each bootstrap account must use a unique initial temporary password."
            )
        seen_passwords.add(raw_val)
        resolved[email] = raw_val

    return resolved


def bootstrap_initial_users(
    db: Session,
    *,
    settings: Settings,
    supplied_secret: Optional[str],
    confirm_production_db: bool,
    allow_non_supabase_override: bool = False,
) -> BootstrapRunSummary:
    """Idempotently create the four initial production accounts without modifying existing ones."""
    validate_bootstrap_secret(supplied_secret, settings.bootstrap_secret)
    target_display = validate_supabase_production_target(
        settings.database_url,
        confirm_production_db=confirm_production_db,
        allow_non_supabase_override=allow_non_supabase_override,
    )
    passwords_by_email = validate_bootstrap_passwords(settings)

    results: list[BootstrapUserResult] = []
    created_count = 0
    skipped_count = 0

    for email, full_name, role, _attr_name in PRODUCTION_BOOTSTRAP_ACCOUNTS:
        existing = get_user_by_email(db, email)
        if existing is not None:
            skipped_count += 1
            results.append(
                BootstrapUserResult(
                    email=existing.email,
                    full_name=existing.full_name,
                    role=RoleName(existing.role),
                    status="skipped_existing",
                    must_change_password=bool(existing.must_change_password),
                )
            )
            continue

        created = create_user(
            db,
            UserCreate(
                email=email,
                full_name=full_name,
                password=passwords_by_email[email],
                role=role,
            ),
            actor_id=None,
            actor_role=RoleName.ADMINISTRATOR,
            must_change_password=True,
        )
        created_count += 1
        results.append(
            BootstrapUserResult(
                email=created.email,
                full_name=created.full_name,
                role=RoleName(created.role),
                status="created",
                must_change_password=bool(created.must_change_password),
            )
        )

    record_audit_event(
        db,
        actor_id=None,
        actor_role=RoleName.ADMINISTRATOR,
        action="system.bootstrap_executed",
        entity_type="bootstrap",
        entity_id="production_initial_users",
        summary=(
            f"Executed idempotent user bootstrap against {target_display}: "
            f"created={created_count}, skipped_existing={skipped_count}."
        ),
        after_state={
            "target_database": target_display,
            "created_count": created_count,
            "skipped_count": skipped_count,
            "roles": [item.role.value for item in results],
        },
        commit=True,
    )
    logger.info(
        "Production user bootstrap completed",
        extra={
            "extra_data": {
                "target_database": target_display,
                "created_count": created_count,
                "skipped_count": skipped_count,
            }
        },
    )

    return BootstrapRunSummary(
        target_database=target_display,
        created_count=created_count,
        skipped_count=skipped_count,
        users=results,
    )
