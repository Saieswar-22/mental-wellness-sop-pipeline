"""Typer CLI (`mw-sop`) reusing backend services, RBAC, and mock-first guarantees."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional
from uuid import uuid4

import typer
from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.permissions import Permission, RoleName, has_permission
from app.db.models.user import User
from app.db.session import check_database_health, get_engine, get_session_factory
from app.orchestration.orchestrator import PipelineOrchestrator
from app.providers.base import ProviderConfigurationError
from app.providers.factory import get_llm_provider
from app.rag.ingestion import build_storage_backend, get_rag_status, ingest_published_sops
from app.rag.retrieval import FAISSSOPRetriever
from app.rag.vector_store import FAISSVectorStore
from app.schemas.common import ProviderMode
from app.schemas.health import DatabaseHealth, HealthResponse
from app.schemas.incident import IncidentCreate
from app.services.bootstrap_service import (
    BootstrapAuthorizationError,
    BootstrapTargetError,
    bootstrap_initial_users,
)
from app.services.user_service import PasswordPolicyError, authenticate_user

APP_VERSION = "0.1.0"
BACKEND_ROOT = Path(__file__).resolve().parents[1]

app = typer.Typer(
    name="mw-sop",
    help="Mental Wellness Crisis Response SOP Pipeline administrative & operational CLI.",
    no_args_is_help=True,
)
db_app = typer.Typer(help="Database connectivity and Alembic migration commands.")
rag_app = typer.Typer(help="Published-only FAISS RAG index administration (Administrator).")
workflow_app = typer.Typer(help="Synthetic operational workflow execution commands.")

app.add_typer(db_app, name="db")
app.add_typer(rag_app, name="rag")
app.add_typer(workflow_app, name="workflow")
bootstrap_app = typer.Typer(
    help="One-time production credential bootstrap commands (CLI-only)."
)
app.add_typer(bootstrap_app, name="bootstrap")


def _emit(payload: object) -> None:
    typer.echo(json.dumps(payload, indent=2, default=str))


def _resolve_alembic_config(settings: Settings) -> AlembicConfig:
    ini_path = BACKEND_ROOT / "alembic.ini"
    cfg = AlembicConfig(str(ini_path))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", settings.database_url)
    return cfg


def _authorize_cli_user(
    db: Session,
    *,
    email: Optional[str],
    password: Optional[str],
    required_permission: Permission,
) -> User:
    resolved_email = email or os.environ.get("MW_SOP_CLI_EMAIL")
    if not resolved_email:
        resolved_email = typer.prompt("Authorized user email")
    resolved_password = password or os.environ.get("MW_SOP_CLI_PASSWORD")
    if not resolved_password:
        resolved_password = typer.prompt("Password", hide_input=True)

    user = authenticate_user(db, resolved_email, resolved_password)
    if user is None:
        typer.secho("Authentication failed: invalid or inactive credentials.", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

    if not has_permission(RoleName(user.role), required_permission):
        typer.secho(
            f"Authorization error: role '{user.role}' lacks permission '{required_permission.value}'.",
            fg=typer.colors.RED,
            err=True,
        )
        raise typer.Exit(code=1)
    return user


@app.command("version")
def cli_version() -> None:
    """Display application version and non-secret runtime configuration summary."""
    settings = get_settings()
    _emit(
        {
            "application": settings.app_name,
            "version": APP_VERSION,
            "environment": settings.app_env,
            "llm_provider": settings.llm_provider,
            "groq_configured": bool(settings.groq_api_key),
            "embedding_model": settings.embedding_model,
        }
    )


@app.command("health")
def cli_health() -> None:
    """Check application readiness and database connectivity without exposing secrets."""
    settings = get_settings()
    try:
        with get_session_factory()() as db:
            db_ok, db_error = check_database_health(db)
    except Exception as exc:
        db_ok, db_error = False, type(exc).__name__
    report = HealthResponse(
        application_status="ok",
        environment=settings.app_env,
        llm_provider=ProviderMode(settings.llm_provider),
        jurisdiction=settings.jurisdiction,
        organization_type=settings.organization_type,
        database=DatabaseHealth(
            status="up" if db_ok else "down",
            connected=db_ok,
            error=db_error,
        ),
    )
    _emit(report.model_dump(mode="json"))
    if not db_ok:
        raise typer.Exit(code=1)


@db_app.command("status")
def db_status() -> None:
    """Report live PostgreSQL/DB connectivity and current vs head Alembic revisions."""
    settings = get_settings()
    try:
        with get_session_factory()() as db:
            db_ok, db_error = check_database_health(db)
    except Exception as exc:
        db_ok, db_error = False, type(exc).__name__
    if not db_ok:
        _emit({"connected": False, "error": db_error, "current_revision": None, "head_revision": None})
        raise typer.Exit(code=1)

    cfg = _resolve_alembic_config(settings)
    head_rev = ScriptDirectory.from_config(cfg).get_current_head()
    with get_session_factory()() as db:
        current_rev = MigrationContext.configure(db.connection()).get_current_revision()

    _emit(
        {
            "connected": True,
            "current_revision": current_rev,
            "head_revision": head_rev,
            "up_to_date": current_rev == head_rev,
        }
    )


@db_app.command("migrate")
def db_migrate(
    email: Optional[str] = typer.Option(None, "--email", help="Administrator email"),
    password: Optional[str] = typer.Option(None, "--password", help="Administrator password"),
    yes: bool = typer.Option(False, "--yes", help="Confirm running Alembic upgrade head."),
) -> None:
    """Run Alembic upgrade head after verifying Administrator authorization."""
    settings = get_settings()
    if not yes:
        typer.confirm("Apply pending Alembic migrations ('upgrade head')?", abort=True)

    with get_session_factory()() as db:
        _authorize_cli_user(
            db,
            email=email,
            password=password,
            required_permission=Permission.SETTINGS_MANAGE,
        )

    cfg = _resolve_alembic_config(settings)
    alembic_command.upgrade(cfg, "head")
    typer.secho("Database migrations applied cleanly to 'head'.", fg=typer.colors.GREEN)


@rag_app.command("status")
def rag_status(
    email: Optional[str] = typer.Option(None, "--email", help="Administrator email"),
    password: Optional[str] = typer.Option(None, "--password", help="Administrator password"),
) -> None:
    """Inspect active FAISS index status and published chunk counts (Administrator only)."""
    settings = get_settings()
    with get_session_factory()() as db:
        _authorize_cli_user(
            db,
            email=email,
            password=password,
            required_permission=Permission.RAG_MANAGE,
        )
        status_report = get_rag_status(db, settings=settings)
        _emit(status_report.model_dump(mode="json"))


@rag_app.command("index")
def rag_index(
    email: Optional[str] = typer.Option(None, "--email", help="Administrator email"),
    password: Optional[str] = typer.Option(None, "--password", help="Administrator password"),
) -> None:
    """Index active published SOP versions into FAISS (Administrator only)."""
    settings = get_settings()
    with get_session_factory()() as db:
        actor = _authorize_cli_user(
            db,
            email=email,
            password=password,
            required_permission=Permission.RAG_MANAGE,
        )
        job = ingest_published_sops(db, settings=settings, actor=actor, job_type="full_rebuild")
        _emit(
            {
                "job_id": str(job.id),
                "status": job.status,
                "index_version": job.index_version,
                "chunk_count": job.chunk_count,
                "error_message": job.error_message,
            }
        )
        if job.status == "failed":
            raise typer.Exit(code=1)


@rag_app.command("rebuild")
def rag_rebuild(
    email: Optional[str] = typer.Option(None, "--email", help="Administrator email"),
    password: Optional[str] = typer.Option(None, "--password", help="Administrator password"),
) -> None:
    """Rebuild the entire FAISS index from published PostgreSQL SOPs (Administrator only)."""
    settings = get_settings()
    with get_session_factory()() as db:
        actor = _authorize_cli_user(
            db,
            email=email,
            password=password,
            required_permission=Permission.RAG_MANAGE,
        )
        job = ingest_published_sops(db, settings=settings, actor=actor, job_type="full_rebuild")
        _emit(
            {
                "job_id": str(job.id),
                "status": job.status,
                "index_version": job.index_version,
                "chunk_count": job.chunk_count,
                "error_message": job.error_message,
            }
        )
        if job.status == "failed":
            raise typer.Exit(code=1)


@rag_app.command("verify")
def rag_verify(
    email: Optional[str] = typer.Option(None, "--email", help="Administrator email"),
    password: Optional[str] = typer.Option(None, "--password", help="Administrator password"),
) -> None:
    """Verify FAISS vector parity and SHA-256 manifest integrity against DB (Administrator only)."""
    settings = get_settings()
    with get_session_factory()() as db:
        _authorize_cli_user(
            db,
            email=email,
            password=password,
            required_permission=Permission.RAG_MANAGE,
        )
        store = FAISSVectorStore(build_storage_backend(settings))
        report = store.verify_integrity(db)
        _emit(report.model_dump(mode="json"))
        if not report.healthy:
            raise typer.Exit(code=1)


@workflow_app.command("run-synthetic")
def workflow_run_synthetic(
    scenario: str = typer.Option(
        "complete",
        "--scenario",
        help="Synthetic scenario hint: complete, missing_info, contradictory, immediate_concern, no_sop_match",
    ),
    provider_mode: Optional[ProviderMode] = typer.Option(
        None,
        "--provider",
        help="Override provider ('mock' works offline without Groq keys).",
    ),
    email: Optional[str] = typer.Option(None, "--email", help="Operator or Administrator email"),
    password: Optional[str] = typer.Option(None, "--password", help="Account password"),
) -> None:
    """Run the 5-agent synthetic workflow via PipelineOrchestrator and FAISSSOPRetriever."""
    base_settings = get_settings()
    resolved_settings = (
        base_settings.model_copy(update={"llm_provider": provider_mode.value})
        if provider_mode is not None
        else base_settings
    )
    try:
        provider = get_llm_provider(resolved_settings)
    except ProviderConfigurationError as exc:
        typer.secho(f"Provider configuration error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from exc

    payload = IncidentCreate(
        title=f"CLI synthetic workflow ({scenario})",
        incident_category="distress_report",
        reported_at_text=None if scenario == "missing_info" else "14:00 local time",
        location_context=None if scenario == "missing_info" else "Synthetic East Hall",
        reporter_role="Incident Operator",
        synthetic_subject_alias=f"Synthetic-CLI-{scenario}",
        narrative_summary="Synthetic incident executed via mw-sop CLI for operational pipeline verification.",
        immediate_safety_concern_reported=True if scenario == "immediate_concern" else False,
        support_requested="Duty supervisor consultation",
        is_synthetic=True,
    )

    trace_id = f"cli-trace-{uuid4().hex[:12]}"
    with get_session_factory()() as db:
        actor = _authorize_cli_user(
            db,
            email=email,
            password=password,
            required_permission=Permission.INCIDENT_RUN_WORKFLOW,
        )
        retriever = FAISSSOPRetriever(db=db, settings=resolved_settings, trace_id=trace_id)
        orchestrator = PipelineOrchestrator(
            provider=provider,
            sop_retriever=retriever,
            db=db,
        )
        result = orchestrator.run_pipeline(
            payload,
            actor_id=actor.id,
            actor_role=RoleName(actor.role),
            trace_id=trace_id,
            pause_on_needs_info=(scenario == "missing_info"),
            scenario_hint=scenario,
        )
        _emit(result.model_dump(mode="json"))


@bootstrap_app.command("run")
def bootstrap_run(
    secret: Optional[str] = typer.Option(
        None,
        "--secret",
        envvar="BOOTSTRAP_SECRET",
        help="Authorization secret matching BOOTSTRAP_SECRET (minimum 32 characters).",
    ),
    confirm_production_db: bool = typer.Option(
        False,
        "--confirm-production-db",
        help="Explicitly confirm execution against the production Supabase PostgreSQL target.",
    ),
    allow_non_supabase_test_db: bool = typer.Option(
        False,
        "--allow-non-supabase-test-db",
        hidden=True,
        help="Internal test-harness override allowing non-Supabase DB targets.",
    ),
) -> None:
    """Idempotently bootstrap the four initial production accounts using env-provided credentials."""
    settings = get_settings()
    try:
        with get_session_factory()() as db:
            summary = bootstrap_initial_users(
                db,
                settings=settings,
                supplied_secret=secret,
                confirm_production_db=confirm_production_db,
                allow_non_supabase_override=allow_non_supabase_test_db,
            )
    except (
        BootstrapAuthorizationError,
        BootstrapTargetError,
        PasswordPolicyError,
    ) as exc:
        typer.secho(f"Bootstrap rejected: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from exc

    _emit(summary.model_dump(mode="json"))


if __name__ == "__main__":
    app()
