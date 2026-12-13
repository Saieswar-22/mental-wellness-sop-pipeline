"""Controlled SOP document, version, section, and reference schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema
from app.schemas.workflow import SOPStatus

STANDARD_SOP_SECTIONS: tuple[str, ...] = (
    "Document Control",
    "Purpose",
    "Scope",
    "Definitions and Abbreviations",
    "Roles and Responsibilities",
    "Preconditions and Required Resources",
    "Procedure / Workflow",
    "Decision Points and Escalation",
    "Documentation and Records",
    "Exceptions and Special Cases",
    "References",
    "Related Documents",
    "Revision History",
    "Approval and Authorization",
)


class SOPSectionData(BaseSchema):
    """Single structured section within an SOP version."""

    section_number: int = Field(..., ge=1, le=14)
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(default="")


class SOPReferenceCreate(BaseSchema):
    """Authoritative source metadata linked to an SOP version."""

    title: str = Field(..., min_length=2, max_length=300)
    publisher: str = Field(..., min_length=2, max_length=200)
    publication_date: Optional[str] = Field(default=None, max_length=50)
    url: Optional[str] = Field(default=None, max_length=500)
    exact_location: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Exact page, section, paragraph, or provision",
    )


class SOPReferenceResponse(SOPReferenceCreate):
    """Persisted SOP reference record."""

    id: UUID
    sop_version_id: UUID


class SOPCreate(BaseSchema):
    """Administrator request to register a new controlled SOP."""

    sop_code: str = Field(
        ...,
        pattern=r"^[A-Z]{2,10}-\d{3}$",
        description="Controlled identifier, e.g. MW-001",
    )
    title: str = Field(..., min_length=3, max_length=200)
    owner_department: str = Field(..., min_length=2, max_length=150)


class SOPVersionCreate(BaseSchema):
    """Administrator request to create or update a draft SOP version."""

    version_number: str = Field(..., min_length=1, max_length=30)
    effective_date: Optional[date] = None
    review_date: Optional[date] = None
    sections: list[SOPSectionData] = Field(default_factory=list)
    references: list[SOPReferenceCreate] = Field(default_factory=list)
    change_summary: Optional[str] = Field(default=None, max_length=500)


class SOPApprovalAction(BaseSchema):
    """Administrator lifecycle transition action with comment."""

    target_status: SOPStatus
    comment: str = Field(..., min_length=3, max_length=1000)


class SOPApprovalResponse(BaseSchema):
    """Persisted lifecycle decision and approval record."""

    id: UUID
    sop_version_id: UUID
    actor_id: Optional[UUID] = None
    actor_email: Optional[str] = None
    from_status: SOPStatus
    to_status: SOPStatus
    decision: str
    comment: str
    decided_at: datetime


class SOPVersionSummary(BaseSchema):
    """Compact version metadata for library and history views."""

    id: UUID
    sop_id: UUID
    sop_code: str
    title: str
    owner_department: str
    version_number: str
    status: SOPStatus
    effective_date: Optional[date] = None
    review_date: Optional[date] = None
    change_summary: Optional[str] = None
    rag_index_status: str = "not_indexed"
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime] = None
    archived_at: Optional[datetime] = None


class SOPVersionDetail(BaseSchema):
    """Detailed view of a controlled SOP version."""

    id: UUID
    sop_id: UUID
    sop_code: str
    title: str
    owner_department: str
    version_number: str
    status: SOPStatus
    effective_date: Optional[date] = None
    review_date: Optional[date] = None
    change_summary: Optional[str] = None
    sections: list[SOPSectionData] = Field(default_factory=list)
    references: list[SOPReferenceResponse] = Field(default_factory=list)
    approvals: list[SOPApprovalResponse] = Field(default_factory=list)
    rag_index_status: str = "not_indexed"
    created_at: datetime
    updated_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    archived_at: Optional[datetime] = None


class SOPSummaryResponse(BaseSchema):
    """Master SOP summary with active/latest version info."""

    id: UUID
    sop_code: str
    title: str
    owner_department: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    versions: list[SOPVersionSummary] = Field(default_factory=list)
