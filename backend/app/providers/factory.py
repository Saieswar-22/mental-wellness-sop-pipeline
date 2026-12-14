"""Provider selection factory controlled by application configuration."""

from __future__ import annotations

from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.providers.base import LLMProvider, ProviderConfigurationError
from app.providers.groq_provider import GroqProvider
from app.providers.mock_provider import DeterministicMockProvider
from app.schemas.common import ProviderMode
from app.services.setting_service import resolve_active_provider_mode


def get_llm_provider(
    settings: Optional[Settings] = None,
    *,
    db: Optional[Session] = None,
    http_client: Optional[httpx.Client] = None,
) -> LLMProvider:
    """Instantiate the configured LLMProvider (persisted runtime setting, mock default, or Groq)."""
    resolved = settings or get_settings()
    mode = resolve_active_provider_mode(db, resolved)

    if mode == ProviderMode.MOCK:
        return DeterministicMockProvider()
    if mode == ProviderMode.GROQ:
        return GroqProvider(settings=resolved, http_client=http_client)

    raise ProviderConfigurationError(f"Unsupported LLM provider mode: {mode}")
