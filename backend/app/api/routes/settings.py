"""Administrator-only system settings routes (/api/settings)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, require_permissions
from app.core.config import Settings, get_settings
from app.core.permissions import Permission, RoleName
from app.db.models.user import User
from app.db.session import get_db
from app.providers.mock_provider import DeterministicMockProvider
from app.schemas.common import ProviderMode
from app.schemas.setting import (
    ProviderStatusResponse,
    SystemSettingResponse,
    SystemSettingUpdate,
)
from app.services.setting_service import list_settings, upsert_setting

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/provider-status", response_model=ProviderStatusResponse)
def get_provider_status(
    _: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> ProviderStatusResponse:
    """Return active LLM/mock provider status without exposing secrets."""
    mode = ProviderMode(settings.llm_provider)
    is_mock = mode == ProviderMode.MOCK
    return ProviderStatusResponse(
        provider=mode,
        model=DeterministicMockProvider.model_name if is_mock else settings.groq_model,
        is_simulated=is_mock,
        groq_configured=bool(settings.groq_api_key and settings.groq_api_key.strip()),
    )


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
    setting = upsert_setting(
        db,
        key,
        payload,
        actor_id=current_user.id,
        actor_role=RoleName(current_user.role),
    )
    return SystemSettingResponse.model_validate(setting)
