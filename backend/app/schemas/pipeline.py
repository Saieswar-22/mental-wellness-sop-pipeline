"""Typed input/output schemas for the Phase 3 agent pipeline and orchestrator."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import Field

from app.schemas.agents import (
    AuditAgentOutput,
    IntakeAgentOutput,
    OperationalFlag,
    ResponsePlanningAgentOutput,
    RetrievedPassage,
    SOPRetrievalAgentOutput,
    TriageAgentOutput,
)
from app.schemas.common import AgentExecutionStatus, AgentName, BaseSchema, ProviderMode
from app.schemas.incident import IncidentCreate
from app.schemas.workflow import IncidentStatus


class IntakeAgentInput(BaseSchema):
    """Typed input to the Intake Agent."""

    incident: IncidentCreate
    scenario_hint: Optional[str] = None


class TriageAgentInput(BaseSchema):
    """Typed input to the non-clinical Triage Agent."""

    incident: IncidentCreate
    intake_output: IntakeAgentOutput
    retrieved_passages: list[RetrievedPassage] = Field(default_factory=list)
    rubric_version: str = "rubric-v1"
    scenario_hint: Optional[str] = None


class SOPRetrievalAgentInput(BaseSchema):
    """Typed input to the SOP Retrieval Agent."""

    query: str = Field(..., min_length=1)
    incident_category: str = Field(..., min_length=1)
    operational_flags: list[OperationalFlag] = Field(default_factory=list)
    available_passages: list[RetrievedPassage] = Field(default_factory=list)
    index_version: Optional[str] = None
    scenario_hint: Optional[str] = None


class ResponsePlanningAgentInput(BaseSchema):
    """Typed input to the Response Planning Agent."""

    incident: IncidentCreate
    intake_output: IntakeAgentOutput
    triage_output: TriageAgentOutput
    retrieval_output: SOPRetrievalAgentOutput
    scenario_hint: Optional[str] = None


class AuditAgentInput(BaseSchema):
    """Typed input to the Audit Agent."""

    workflow_status: IncidentStatus
    intake_output: Optional[IntakeAgentOutput] = None
    triage_output: Optional[TriageAgentOutput] = None
    retrieval_output: Optional[SOPRetrievalAgentOutput] = None
    planning_output: Optional[ResponsePlanningAgentOutput] = None
    human_review_approved: bool = False
    published_sop_ids: Optional[set[str]] = None
    scenario_hint: Optional[str] = None


class AgentExecutionSummary(BaseSchema):
    """Serializable summary of a persisted AgentExecution record."""

    id: Optional[UUID] = None
    workflow_run_id: Optional[UUID] = None
    trace_id: str
    agent_name: AgentName
    step_order: int = Field(..., ge=1)
    attempt_number: int = Field(default=1, ge=1)
    status: AgentExecutionStatus
    provider: ProviderMode
    model: str
    is_simulated: bool
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class PipelineRunResult(BaseSchema):
    """End-to-end result returned by PipelineOrchestrator."""

    workflow_run_id: Optional[UUID] = None
    trace_id: str
    incident_ref: str
    final_status: IncidentStatus
    provider: ProviderMode
    model: str
    is_simulated: bool
    executions: list[AgentExecutionSummary] = Field(default_factory=list)
    intake_output: Optional[IntakeAgentOutput] = None
    triage_output: Optional[TriageAgentOutput] = None
    retrieval_output: Optional[SOPRetrievalAgentOutput] = None
    response_planning_output: Optional[ResponsePlanningAgentOutput] = None
    audit_output: Optional[AuditAgentOutput] = None
    error_message: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
