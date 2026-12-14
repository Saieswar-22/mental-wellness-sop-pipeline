"""Incident intake and operational record schemas (synthetic/operational only)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import Field

from app.schemas.agents import (
    ConcernAssessment,
    ConcernUrgencyLevel,
    OperationalFlag,
    ProceduralStep,
)
from app.schemas.common import BaseSchema, ProviderMode, SourceReference
from app.schemas.workflow import IncidentStatus


class IncidentCreate(BaseSchema):
    """Guided intake payload for creating a synthetic/operational incident record."""

    title: str = Field(..., min_length=3, max_length=200)
    incident_category: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Operational category, e.g. distress_report or referral_request",
    )
    reported_at_text: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Reporter-supplied time description",
    )
    location_context: Optional[str] = Field(default=None, max_length=200)
    reporter_role: str = Field(..., min_length=2, max_length=100)
    synthetic_subject_alias: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Fictional identifier for development/demo records",
    )
    narrative_summary: str = Field(..., min_length=10, max_length=5000)
    immediate_safety_concern_reported: Optional[bool] = None
    support_requested: Optional[str] = Field(default=None, max_length=500)
    additional_context: Optional[str] = Field(default=None, max_length=3000)
    is_synthetic: bool = Field(
        default=True,
        description="Explicitly marks synthetic/demo data records",
    )


class IncidentUpdate(BaseSchema):
    """Editable operational incident fields prior to finalization."""

    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    incident_category: Optional[str] = Field(default=None, min_length=2, max_length=100)
    reported_at_text: Optional[str] = Field(default=None, max_length=100)
    location_context: Optional[str] = Field(default=None, max_length=200)
    narrative_summary: Optional[str] = Field(default=None, min_length=10, max_length=5000)
    immediate_safety_concern_reported: Optional[bool] = None
    support_requested: Optional[str] = Field(default=None, max_length=500)
    additional_context: Optional[str] = Field(default=None, max_length=3000)


class IncidentSummary(BaseSchema):
    """Table/list view summary of an incident."""

    id: UUID
    reference_code: str
    title: str
    incident_category: str
    status: IncidentStatus
    created_by_id: UUID
    is_synthetic: bool
    urgency_level: Optional[ConcernUrgencyLevel] = None
    escalation_required: Optional[bool] = None
    created_at: datetime
    updated_at: datetime


class IncidentDetail(IncidentSummary):
    """Detailed incident record returned for authorized viewers."""

    reported_at_text: Optional[str] = None
    location_context: Optional[str] = None
    reporter_role: str
    synthetic_subject_alias: str
    narrative_summary: str
    immediate_safety_concern_reported: Optional[bool] = None
    support_requested: Optional[str] = None
    additional_context: Optional[str] = None
    latest_workflow_run_id: Optional[UUID] = None
    finalized_by_id: Optional[UUID] = None
    finalized_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


class IncidentSubmitRequest(BaseSchema):
    """Optional workflow execution flags when submitting an incident."""

    pause_on_needs_info: bool = False
    scenario_hint: Optional[str] = None


class ProposedResponseDetail(BaseSchema):
    """Persisted proposed procedural plan and preserved SOP references."""

    id: UUID
    incident_id: UUID
    workflow_run_id: UUID
    trace_id: str
    version_number: int
    status: str
    summary: str
    proposed_steps: list[ProceduralStep] = Field(default_factory=list)
    operational_flags: list[OperationalFlag] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    information_gaps: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    source_references: list[SourceReference] = Field(default_factory=list)
    audit_summary: dict[str, Any] = Field(default_factory=dict)
    concern_assessment: Optional[ConcernAssessment] = None
    provider: ProviderMode
    model: str
    is_simulated: bool
    requires_human_review: bool
    created_at: datetime


class ActivityTimelineEntry(BaseSchema):
    """Single chronological event in an incident's activity timeline."""

    timestamp: datetime
    source: str
    event_type: str
    actor_id: Optional[UUID] = None
    actor_role: Optional[str] = None
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
