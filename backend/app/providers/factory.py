"""Provider selection factory controlled by application configuration."""

from __future__ import annotations

from typing import Optional

import httpx

from app.core.config import Settings, get_settings
from app.providers.base import LLMProvider, ProviderConfigurationError
from app.providers.groq_provider import GroqProvider
from app.providers.mock_provider import DeterministicMockProvider
from app.schemas.common import ProviderMode


def get_llm_provider(
    settings: Optional[Settings] = None,
    *,
    http_client: Optional[httpx.Client] = None,
) -> LLMProvider:
    """Instantiate the configured LLMProvider (mock default or Groq)."""
    resolved = settings or get_settings()
    mode = ProviderMode(resolved.llm_provider)

    if mode == ProviderMode.MOCK:
        return DeterministicMockProvider()
    if mode == ProviderMode.GROQ:
        return GroqProvider(settings=resolved, http_client=http_client)

    raise ProviderConfigurationError(f"Unsupported LLM provider mode: {mode}")
