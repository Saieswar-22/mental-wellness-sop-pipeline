"""Health check response schema."""

from __future__ import annotations

from typing import Literal, Optional

from app.schemas.common import BaseSchema, ProviderMode


class DatabaseHealth(BaseSchema):
    """Database connectivity status reported separately from application status."""

    status: Literal["up", "down"]
    connected: bool
    error: Optional[str] = None


class HealthResponse(BaseSchema):
    """Health probe payload separating application readiness and DB connectivity."""

    application_status: Literal["ok"] = "ok"
    environment: str
    llm_provider: ProviderMode
    jurisdiction: str
    organization_type: str
    database: DatabaseHealth
