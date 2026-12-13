"""Shared schema primitives, enums, and citation structures."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BaseSchema(BaseModel):
    """Base Pydantic configuration shared across API and agent schemas."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ProviderMode(str, Enum):
    """Supported AI execution providers."""

    MOCK = "mock"
    GROQ = "groq"


class AgentName(str, Enum):
    """Five specialized pipeline agents."""

    INTAKE = "intake"
    TRIAGE = "triage"
    SOP_RETRIEVAL = "sop_retrieval"
    RESPONSE_PLANNING = "response_planning"
    AUDIT = "audit"


class AgentExecutionStatus(str, Enum):
    """Execution states for an individual agent run."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    NEEDS_INPUT = "needs_input"
    FAILED = "failed"


class ReviewDecision(str, Enum):
    """Authorized human reviewer decisions."""

    APPROVE = "approve"
    REJECT = "reject"
    REQUEST_REVISION = "request_revision"


class SourceReference(BaseSchema):
    """Traceable reference to an approved, published SOP passage."""

    sop_id: str = Field(..., min_length=1, description="SOP document ID, e.g. MW-001")
    sop_title: str = Field(..., min_length=1)
    sop_version_id: Optional[UUID] = None
    version_number: str = Field(..., min_length=1, description="Published version label")
    section_number: Optional[str] = None
    section_title: str = Field(..., min_length=1)
    page_number: Optional[int] = Field(default=None, ge=1)
    chunk_id: Optional[str] = None
    excerpt: Optional[str] = None
    relevance_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    indexed_at: Optional[datetime] = None
