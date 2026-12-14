"""Administrator-only system settings routes (/api/settings)."""

from __future__ import annotations

from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, require_permissions
from app.core.config import Settings, get_settings
from app.core.permissions import Permission, RoleName
from app.db.models.user import User
from app.db.session import get_db
from app.providers.base import (
    ProviderConfigurationError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.schemas.setting import (
    ProviderStatusResponse,
    ProviderSwitchRequest,
    SystemSettingResponse,
    SystemSettingUpdate,
)
from app.services.setting_service import (
    get_provider_status_summary,
    list_settings,
    switch_llm_provider,
    upsert_setting,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


def get_groq_validation_client() -> Optional[httpx.Client]:
    """Dependency hook allowing tests to inject an HTTP transport for Groq validation."""
    return None


@router.get("/provider-status", response_model=ProviderStatusResponse)
def get_provider_status(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProviderStatusResponse:
    """Return active LLM/mock provider status without exposing secrets."""
    return get_provider_status_summary(db, settings)


@router.put("/provider", response_model=ProviderStatusResponse)
def switch_provider_endpoint(
    payload: ProviderSwitchRequest,
    current_user: User = Depends(require_permissions(Permission.SETTINGS_MANAGE)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    http_client: Optional[httpx.Client] = Depends(get_groq_validation_client),
) -> ProviderStatusResponse:
    """Switch active AI provider at runtime (Administrator only)."""
    try:
        return switch_llm_provider(
            db,
            target_provider=payload.provider,
            settings=settings,
            actor_id=current_user.id,
            actor_role=RoleName(current_user.role),
            http_client=http_client,
        )
    except ProviderConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except (ProviderTimeoutError, ProviderUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get("", response_model=list[SystemSettingResponse])
def get_settings_list(
    _: User = Depends(require_permissions(Permission.SETTINGS_MANAGE)),
    db: Session = Depends(get_db),
) -> list[SystemSettingResponse]:
    """List configurable system settings (Administrator only)."""
    return [SystemSettingResponse.model_validate(s) for s in list_settings(db)]


@router.put("/{key}", response_model=SystemSettingResponse)
def put_setting(
    key: str,
    payload: SystemSettingUpdate,
    current_user: User = Depends(require_permissions(Permission.SETTINGS_MANAGE)),
    db: Session = Depends(get_db),
) -> SystemSettingResponse:
    """Upsert a configurable system setting (Administrator only)."""
    try:
        setting = upsert_setting(
            db,
            key,
            payload,
            actor_id=current_user.id,
            actor_role=RoleName(current_user.role),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return SystemSettingResponse.model_validate(setting)
