"""Configurable system settings and runtime AI provider persistence service."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.permissions import RoleName
from app.db.models.setting import SystemSetting
from app.providers.base import (
    ProviderConfigurationError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.providers.mock_provider import DeterministicMockProvider
from app.schemas.common import ProviderMode
from app.schemas.setting import ProviderStatusResponse, SystemSettingUpdate
from app.services.audit_service import record_audit_event

LLM_PROVIDER_SETTING_KEY = "llm_provider"
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
_FORBIDDEN_SECRET_FRAGMENTS = ("api_key", "secret", "password", "token")


def _is_forbidden_secret_key(normalized_key: str) -> bool:
    return any(frag in normalized_key for frag in _FORBIDDEN_SECRET_FRAGMENTS)


def resolve_active_provider_mode(
    db: Optional[Session],
    settings: Settings,
) -> ProviderMode:
    """Resolve effective provider mode from persisted non-secret DB state or default config."""
    if db is not None:
        try:
            row = db.get(SystemSetting, LLM_PROVIDER_SETTING_KEY)
        except SQLAlchemyError:
            row = None
        if row is not None and row.value:
            candidate = row.value.strip().lower()
            if candidate in (ProviderMode.MOCK.value, ProviderMode.GROQ.value):
                return ProviderMode(candidate)
    return ProviderMode(settings.llm_provider or ProviderMode.MOCK.value)


def get_provider_status_summary(
    db: Optional[Session],
    settings: Settings,
) -> ProviderStatusResponse:
    """Build non-secret provider metadata for the active runtime provider."""
    mode = resolve_active_provider_mode(db, settings)
    is_mock = mode == ProviderMode.MOCK
    return ProviderStatusResponse(
        provider=mode,
        model=DeterministicMockProvider.model_name if is_mock else settings.groq_model,
        is_simulated=is_mock,
        groq_configured=bool(settings.groq_api_key and settings.groq_api_key.strip()),
    )


def validate_groq_configuration(
    settings: Settings,
    *,
    http_client: Optional[httpx.Client] = None,
) -> None:
    """Verify GROQ_API_KEY is configured and accepted by Groq API before switching."""
    api_key = (settings.groq_api_key or "").strip()
    if not api_key:
        raise ProviderConfigurationError(
            "Cannot switch to Groq: GROQ_API_KEY is not configured in the backend environment."
        )

    headers = {"Authorization": f"Bearer {api_key}"}
    timeout = min(float(settings.groq_timeout_seconds), 8.0)
    try:
        if http_client is not None:
            resp = http_client.get(GROQ_MODELS_URL, headers=headers, timeout=timeout)
        else:
            with httpx.Client(timeout=timeout) as client:
                resp = client.get(GROQ_MODELS_URL, headers=headers)
    except httpx.TimeoutException as exc:
        raise ProviderTimeoutError(
            "Timed out while validating Groq API credentials. Retained current provider."
        ) from exc
    except httpx.RequestError as exc:
        raise ProviderUnavailableError(
            f"Unable to reach Groq API to validate credentials ({type(exc).__name__}). Retained current provider."
        ) from exc

    if resp.status_code in (401, 403):
        raise ProviderConfigurationError(
            f"Groq API key is invalid or unauthorized (HTTP {resp.status_code}). Retained current provider."
        )
    if resp.status_code == 429:
        raise ProviderUnavailableError(
            "Groq API rate limit exceeded while validating credentials (HTTP 429). Retained current provider."
        )
    if resp.status_code >= 500:
        raise ProviderUnavailableError(
            f"Groq API is currently unavailable (HTTP {resp.status_code}). Retained current provider."
        )
    if resp.status_code >= 400:
        raise ProviderConfigurationError(
            f"Groq API credential validation failed (HTTP {resp.status_code}). Retained current provider."
        )

    try:
        models_body = resp.json()
    except ValueError:
        models_body = {}
    raw_models = models_body.get("data") if isinstance(models_body, dict) else None
    if isinstance(raw_models, list) and raw_models:
        available_ids = {
            str(item.get("id"))
            for item in raw_models
            if isinstance(item, dict) and item.get("id")
        }
        if available_ids and settings.groq_model not in available_ids:
            raise ProviderConfigurationError(
                f"Configured GROQ_MODEL '{settings.groq_model}' is unavailable on this Groq account. "
                f"Available models include: {', '.join(sorted(available_ids)[:6])}. "
                "Update GROQ_MODEL and try again."
            )


def switch_llm_provider(
    db: Session,
    *,
    target_provider: ProviderMode,
    settings: Settings,
    actor_id: UUID,
    actor_role: RoleName,
    http_client: Optional[httpx.Client] = None,
) -> ProviderStatusResponse:
    """Validate and switch active AI provider at runtime without storing any secrets."""
    previous_mode = resolve_active_provider_mode(db, settings)
    if target_provider == ProviderMode.GROQ:
        validate_groq_configuration(settings, http_client=http_client)

    existing = db.get(SystemSetting, LLM_PROVIDER_SETTING_KEY)
    description = "Active non-secret AI provider selection ('mock' or 'groq')."
    if existing is None:
        db.add(
            SystemSetting(
                key=LLM_PROVIDER_SETTING_KEY,
                value=target_provider.value,
                description=description,
                updated_by_id=actor_id,
            )
        )
    else:
        existing.value = target_provider.value
        existing.description = description
        existing.updated_by_id = actor_id

    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="setting.provider_switched",
        entity_type="system_setting",
        entity_id=LLM_PROVIDER_SETTING_KEY,
        summary=(
            f"Switched active AI provider from '{previous_mode.value}' "
            f"to '{target_provider.value}'."
        ),
        before_state={"provider": previous_mode.value},
        after_state={"provider": target_provider.value},
        commit=False,
    )
    db.commit()
    return get_provider_status_summary(db, settings)


def list_settings(db: Session) -> list[SystemSetting]:
    """Return all persisted system settings ordered by key."""
    return list(db.scalars(select(SystemSetting).order_by(SystemSetting.key.asc())).all())


def upsert_setting(
    db: Session,
    key: str,
    payload: SystemSettingUpdate,
    *,
    actor_id: UUID,
    actor_role: RoleName,
) -> SystemSetting:
    """Create or update a configurable system setting with audit logging."""
    normalized_key = key.strip().lower()
    if _is_forbidden_secret_key(normalized_key):
        raise ValueError(
            "Secrets and API keys must not be stored in system settings."
        )
    if normalized_key == LLM_PROVIDER_SETTING_KEY:
        raise ValueError(
            "Use PUT /api/settings/provider to validate and switch the active AI provider."
        )

    existing = db.get(SystemSetting, normalized_key)
    before = {"value": existing.value} if existing is not None else None

    if existing is None:
        setting = SystemSetting(
            key=normalized_key,
            value=payload.value,
            description=payload.description,
            updated_by_id=actor_id,
        )
        db.add(setting)
    else:
        existing.value = payload.value
        if payload.description is not None:
            existing.description = payload.description
        existing.updated_by_id = actor_id
        setting = existing

    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="setting.upserted",
        entity_type="system_setting",
        entity_id=normalized_key,
        summary=f"Updated system setting '{normalized_key}'.",
        before_state=before,
        after_state={"value": payload.value},
        commit=False,
    )
    db.commit()
    db.refresh(setting)
    return setting
