"""Health check route separating application status and database connectivity."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import check_database_health, get_db
from app.schemas.common import ProviderMode
from app.schemas.health import DatabaseHealth, HealthResponse
from app.services.setting_service import resolve_active_provider_mode

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Report application readiness and database connectivity independently."""
    db_ok, db_error = check_database_health(db)
    active_provider = (
        resolve_active_provider_mode(db, settings)
        if db_ok
        else ProviderMode(settings.llm_provider)
    )
    return HealthResponse(
        application_status="ok",
        environment=settings.app_env,
        llm_provider=active_provider,
        jurisdiction=settings.jurisdiction,
        organization_type=settings.organization_type,
        database=DatabaseHealth(
            status="up" if db_ok else "down",
            connected=db_ok,
            error=db_error,
        ),
    )
