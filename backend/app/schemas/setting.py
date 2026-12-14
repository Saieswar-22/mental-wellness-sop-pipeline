"""System settings schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema, ProviderMode


class ProviderStatusResponse(BaseSchema):
    """Non-secret active AI provider metadata exposed to authenticated users."""

    provider: ProviderMode
    model: str
    is_simulated: bool
    groq_configured: bool


class ProviderSwitchRequest(BaseSchema):
    """Administrator request to switch the active runtime LLM provider."""

    provider: ProviderMode


class SystemSettingUpdate(BaseSchema):
    """Administrator payload to upsert a configurable system setting."""

    value: str = Field(..., min_length=1, max_length=1000)
    description: Optional[str] = Field(default=None, max_length=500)


class SystemSettingResponse(BaseSchema):
    """Persisted system setting record."""

    key: str
    value: str
    description: Optional[str] = None
    updated_by_id: Optional[UUID] = None
    updated_at: datetime
