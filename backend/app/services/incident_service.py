"""Incident workflow, pipeline orchestration integration, gate enforcement, and timeline service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.agents.sop_retrieval_agent import SOPRetriever
from app.core.config import Settings, get_settings
from app.core.permissions import RoleName
from app.db.models.agent_execution import AgentExecution, WorkflowRun
from app.db.models.audit import AuditEvent
from app.db.models.incident import HumanReview, Incident, ProposedResponse
from app.db.models.user import User
from app.orchestration.orchestrator import HumanReviewGateError, PipelineOrchestrator
from app.providers.base import LLMProvider
from app.providers.factory import get_llm_provider
from app.rag.retrieval import FAISSSOPRetriever
from app.schemas.agents import ConcernAssessment, OperationalFlag, ProceduralStep
from app.schemas.common import ProviderMode, ReviewDecision, SourceReference
from app.schemas.incident import (
    ActivityTimelineEntry,
    IncidentCreate,
    IncidentDetail,
    IncidentSummary,
    IncidentUpdate,
    ProposedResponseDetail,
)
from app.schemas.pipeline import PipelineRunResult
from app.schemas.workflow import (
    IncidentStatus,
    InvalidTransitionError,
    validate_incident_transition,
)
from app.services.audit_service import record_audit_event


class IncidentNotFoundError(LookupError):
    """Raised when an incident record cannot be found."""


class IncidentAccessDeniedError(PermissionError):
    """Raised when a user attempts to access or modify an unauthorized incident."""


class IncidentStateError(ValueError):
    """Raised when an operation is disallowed in the incident's current status."""


def utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


def _generate_reference_code() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"INC-{stamp}-{uuid4().hex[:6].upper()}"


def resolve_incident(db: Session, incident_ref: str) -> Incident:
    """Resolve an Incident by UUID or unique reference_code."""
    stmt = select(Incident).options(
        selectinload(Incident.proposed_responses).selectinload(ProposedResponse.reviews),
        selectinload(Incident.reviews),
    )
    try:
        inc_uuid = UUID(incident_ref)
        incident = db.scalar(stmt.where(Incident.id == inc_uuid))
    except ValueError:
        incident = db.scalar(
            stmt.where(Incident.reference_code == incident_ref.strip().upper())
        )
    if incident is None:
        raise IncidentNotFoundError(f"Incident '{incident_ref}' not found.")
    return incident


def ensure_incident_read_access(incident: Incident, actor: User) -> None:
    """Enforce resource-level read scope for Incident Operators."""
    role = RoleName(actor.role)
    if role == RoleName.INCIDENT_OPERATOR and incident.created_by_id != actor.id:
        raise IncidentAccessDeniedError(
            "Incident Operators may only access incidents they created."
        )


def ensure_incident_write_access(incident: Incident, actor: User) -> None:
    """Enforce resource-level write scope for Incident Operators and Administrators."""
    role = RoleName(actor.role)
    if role == RoleName.ADMINISTRATOR:
        return
    if role == RoleName.INCIDENT_OPERATOR and incident.created_by_id == actor.id:
        return
    raise IncidentAccessDeniedError(
        "You do not have permission to modify this incident."
    )


def _extract_summary_triage(
    incident: Incident,
) -> tuple[Optional[str], Optional[bool]]:
    if not incident.proposed_responses:
        return None, None
    latest = sorted(incident.proposed_responses, key=lambda p: p.version_number)[-1]
    ca = latest.concern_assessment_json
    if not isinstance(ca, dict):
        return None, None
    level = ca.get("urgency_level")
    esc = ca.get("escalation_required")
    return (
        str(level) if level is not None else None,
        bool(esc) if esc is not None else None,
    )


def to_incident_summary(incident: Incident) -> IncidentSummary:
    """Map an Incident ORM row to IncidentSummary."""
    urgency_level, escalation_required = _extract_summary_triage(incident)
    return IncidentSummary(
        id=incident.id,
        reference_code=incident.reference_code,
        title=incident.title,
        incident_category=incident.incident_category,
        status=IncidentStatus(incident.status),
        created_by_id=incident.created_by_id,
        is_synthetic=incident.is_synthetic,
        urgency_level=urgency_level,  # type: ignore[arg-type]
        escalation_required=escalation_required,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
    )


def to_incident_detail(incident: Incident) -> IncidentDetail:
    """Map an Incident ORM row to IncidentDetail."""
    urgency_level, escalation_required = _extract_summary_triage(incident)
    return IncidentDetail(
        id=incident.id,
        reference_code=incident.reference_code,
        title=incident.title,
        incident_category=incident.incident_category,
        status=IncidentStatus(incident.status),
        created_by_id=incident.created_by_id,
        is_synthetic=incident.is_synthetic,
        urgency_level=urgency_level,  # type: ignore[arg-type]
        escalation_required=escalation_required,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
        reported_at_text=incident.reported_at_text,
        location_context=incident.location_context,
        reporter_role=incident.reporter_role,
        synthetic_subject_alias=incident.synthetic_subject_alias,
        narrative_summary=incident.narrative_summary,
        immediate_safety_concern_reported=incident.immediate_safety_concern_reported,
        support_requested=incident.support_requested,
        additional_context=incident.additional_context,
        latest_workflow_run_id=incident.latest_workflow_run_id,
        finalized_by_id=incident.finalized_by_id,
        finalized_at=incident.finalized_at,
        closed_at=incident.closed_at,
    )


def to_proposal_detail(proposal: ProposedResponse) -> ProposedResponseDetail:
    """Map a ProposedResponse ORM row to ProposedResponseDetail."""
    return ProposedResponseDetail(
        id=proposal.id,
        incident_id=proposal.incident_id,
        workflow_run_id=proposal.workflow_run_id,
        trace_id=proposal.trace_id,
        version_number=proposal.version_number,
        status=proposal.status,
        summary=proposal.summary,
        proposed_steps=[
            ProceduralStep.model_validate(s) for s in proposal.proposed_steps_json
        ],
        operational_flags=[
            OperationalFlag.model_validate(f) for f in proposal.operational_flags_json
        ],
        missing_information=list(proposal.missing_information_json),
        information_gaps=list(proposal.information_gaps_json),
        assumptions=list(proposal.assumptions_json),
        uncertainty_notes=list(proposal.uncertainty_notes_json),
        source_references=[
            SourceReference.model_validate(r) for r in proposal.source_references_json
        ],
        audit_summary=dict(proposal.audit_summary_json),
        concern_assessment=(
            ConcernAssessment.model_validate(proposal.concern_assessment_json)
            if proposal.concern_assessment_json
            else None
        ),
        provider=ProviderMode(proposal.provider),
        model=proposal.model,
        is_simulated=proposal.is_simulated,
        requires_human_review=proposal.requires_human_review,
        created_at=proposal.created_at,
    )


def create_incident(
    db: Session, payload: IncidentCreate, *, actor: User
) -> Incident:
    """Create a new Draft incident record with audit logging."""
    incident = Incident(
        reference_code=_generate_reference_code(),
        title=payload.title.strip(),
        incident_category=payload.incident_category.strip().lower(),
        reported_at_text=payload.reported_at_text,
        location_context=payload.location_context,
        reporter_role=payload.reporter_role.strip(),
        synthetic_subject_alias=payload.synthetic_subject_alias.strip(),
        narrative_summary=payload.narrative_summary.strip(),
        immediate_safety_concern_reported=payload.immediate_safety_concern_reported,
        support_requested=payload.support_requested,
        additional_context=payload.additional_context,
        is_synthetic=payload.is_synthetic,
        status=IncidentStatus.DRAFT.value,
        created_by_id=actor.id,
    )
    db.add(incident)
    db.flush()

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="incident.created",
        entity_type="incident",
        entity_id=str(incident.id),
        summary=f"Created incident {incident.reference_code} in status 'draft'.",
        after_state={
            "reference_code": incident.reference_code,
            "status": incident.status,
            "incident_category": incident.incident_category,
            "is_synthetic": incident.is_synthetic,
        },
        commit=False,
    )
    db.commit()
    db.expire_all()
    return resolve_incident(db, str(incident.id))


def list_incidents(
    db: Session,
    *,
    actor: User,
    status_filter: Optional[IncidentStatus] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Incident]:
    """List incidents filtered by role scope and optional status."""
    stmt = select(Incident).options(selectinload(Incident.proposed_responses))
    if RoleName(actor.role) == RoleName.INCIDENT_OPERATOR:
        stmt = stmt.where(Incident.created_by_id == actor.id)
    if status_filter is not None:
        stmt = stmt.where(Incident.status == status_filter.value)
    stmt = stmt.order_by(Incident.created_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def update_incident(
    db: Session,
    incident_ref: str,
    payload: IncidentUpdate,
    *,
    actor: User,
) -> Incident:
    """Update permitted draft/clarification/revision fields on an incident."""
    incident = resolve_incident(db, incident_ref)
    ensure_incident_write_access(incident, actor)

    editable_statuses = {
        IncidentStatus.DRAFT.value,
        IncidentStatus.NEEDS_INFORMATION.value,
        IncidentStatus.REVISION_REQUESTED.value,
    }
    if incident.status not in editable_statuses:
        raise IncidentStateError(
            f"Incident '{incident.reference_code}' in status '{incident.status}' cannot be edited."
        )

    changed_fields: list[str] = []
    for field_name in (
        "title",
        "incident_category",
        "reported_at_text",
        "location_context",
        "narrative_summary",
        "immediate_safety_concern_reported",
        "support_requested",
        "additional_context",
    ):
        val = getattr(payload, field_name)
        if val is not None:
            if field_name == "incident_category" and isinstance(val, str):
                val = val.strip().lower()
            elif isinstance(val, str):
                val = val.strip()
            setattr(incident, field_name, val)
            changed_fields.append(field_name)

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="incident.updated",
        entity_type="incident",
        entity_id=str(incident.id),
        summary=f"Updated incident {incident.reference_code} ({len(changed_fields)} field(s)).",
        after_state={"updated_fields": changed_fields, "status": incident.status},
        commit=False,
    )
    db.commit()
    db.expire_all()
    return resolve_incident(db, str(incident.id))


def submit_and_process_incident(
    db: Session,
    incident_ref: str,
    *,
    actor: User,
    settings: Optional[Settings] = None,
    provider: Optional[LLMProvider] = None,
    sop_retriever: Optional[SOPRetriever] = None,
    pause_on_needs_info: bool = False,
    scenario_hint: Optional[str] = None,
) -> tuple[Incident, PipelineRunResult, Optional[ProposedResponse]]:
    """Submit an incident, execute the 5-agent + FAISS RAG pipeline, and persist proposal."""
    incident = resolve_incident(db, incident_ref)
    ensure_incident_write_access(incident, actor)

    current = IncidentStatus(incident.status)
    if current != IncidentStatus.SUBMITTED:
        validate_incident_transition(current, IncidentStatus.SUBMITTED)
        incident.status = IncidentStatus.SUBMITTED.value
        record_audit_event(
            db,
            actor_id=actor.id,
            actor_role=RoleName(actor.role),
            action="incident.submitted",
            entity_type="incident",
            entity_id=str(incident.id),
            summary=f"Submitted incident {incident.reference_code} for workflow processing.",
            before_state={"status": current.value},
            after_state={"status": IncidentStatus.SUBMITTED.value},
            commit=False,
        )
        db.commit()

    cfg = settings or get_settings()
    resolved_provider = provider or get_llm_provider(cfg, db=db)
    trace_id = f"trace-{uuid4().hex[:16]}"
    resolved_retriever = sop_retriever or FAISSSOPRetriever(
        db=db, settings=cfg, trace_id=trace_id
    )

    incident_payload = IncidentCreate(
        title=incident.title,
        incident_category=incident.incident_category,
        reported_at_text=incident.reported_at_text,
        location_context=incident.location_context,
        reporter_role=incident.reporter_role,
        synthetic_subject_alias=incident.synthetic_subject_alias,
        narrative_summary=incident.narrative_summary,
        immediate_safety_concern_reported=incident.immediate_safety_concern_reported,
        support_requested=incident.support_requested,
        additional_context=incident.additional_context,
        is_synthetic=incident.is_synthetic,
    )

    orchestrator = PipelineOrchestrator(
        provider=resolved_provider,
        sop_retriever=resolved_retriever,
        db=db,
    )
    run_result = orchestrator.run_pipeline(
        incident_payload,
        incident_ref=incident.reference_code,
        incident_id=incident.id,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        pause_on_needs_info=pause_on_needs_info,
        scenario_hint=scenario_hint,
        trace_id=trace_id,
    )

    # Refresh incident and link latest workflow run.
    incident = resolve_incident(db, str(incident.id))
    incident.status = run_result.final_status.value
    incident.latest_workflow_run_id = run_result.workflow_run_id

    proposal: Optional[ProposedResponse] = None
    if (
        run_result.workflow_run_id is not None
        and run_result.response_planning_output is not None
    ):
        next_version = (
            max((p.version_number for p in incident.proposed_responses), default=0) + 1
        )
        planning = run_result.response_planning_output
        triage = run_result.triage_output
        audit = run_result.audit_output
        concern_assessment_data = (
            triage.concern_assessment.model_dump(mode="json")
            if triage and triage.concern_assessment is not None
            else None
        )
        proposal_status = (
            "needs_information"
            if run_result.final_status == IncidentStatus.NEEDS_INFORMATION
            else "pending_review"
        )
        proposal = ProposedResponse(
            incident_id=incident.id,
            workflow_run_id=run_result.workflow_run_id,
            trace_id=run_result.trace_id,
            version_number=next_version,
            status=proposal_status,
            summary=planning.summary,
            proposed_steps_json=[
                step.model_dump(mode="json") for step in planning.proposed_steps
            ],
            operational_flags_json=[
                flag.model_dump(mode="json")
                for flag in (triage.operational_flags if triage else [])
            ],
            missing_information_json=list(
                run_result.intake_output.missing_information
                if run_result.intake_output
                else []
            ),
            information_gaps_json=list(planning.information_gaps),
            assumptions_json=list(planning.assumptions),
            uncertainty_notes_json=list(planning.uncertainty_notes),
            source_references_json=[
                ref.model_dump(mode="json") for ref in planning.source_references
            ],
            audit_summary_json=audit.model_dump(mode="json") if audit else {},
            concern_assessment_json=concern_assessment_data,
            provider=run_result.provider.value,
            model=run_result.model,
            is_simulated=run_result.is_simulated,
            requires_human_review=True,
        )
        db.add(proposal)
        db.flush()

        cited_versions = [
            f"{ref.sop_id}@{ref.version_number}" for ref in planning.source_references
        ]
        evidence_refs = [
            {
                "sop_id": ref.sop_id,
                "version_number": ref.version_number,
                "sop_version_id": str(ref.sop_version_id) if ref.sop_version_id else None,
                "section_number": ref.section_number,
                "chunk_id": ref.chunk_id,
            }
            for ref in planning.source_references
        ]
        record_audit_event(
            db,
            actor_id=actor.id,
            actor_role=RoleName(actor.role),
            action="proposal.created",
            entity_type="proposed_response",
            entity_id=str(proposal.id),
            summary=(
                f"Persisted proposed response v{next_version} for {incident.reference_code} "
                f"(status={proposal_status})."
            ),
            after_state={
                "incident_id": str(incident.id),
                "proposal_version": next_version,
                "cited_sops": cited_versions,
                "evidence_references": evidence_refs,
            },
            trace_id=run_result.trace_id,
            provider=run_result.provider,
            model=run_result.model,
            commit=False,
        )

    db.commit()
    db.expire_all()
    incident = resolve_incident(db, str(incident.id))
    if proposal is not None:
        proposal = db.get(ProposedResponse, proposal.id)
    return incident, run_result, proposal


def finalize_incident(
    db: Session, incident_ref: str, *, actor: User
) -> Incident:
    """Finalize an incident strictly after verified human Reviewer approval."""
    incident = resolve_incident(db, incident_ref)
    ensure_incident_write_access(incident, actor) if RoleName(
        actor.role
    ) == RoleName.INCIDENT_OPERATOR else None

    current = IncidentStatus(incident.status)
    latest_proposal = (
        sorted(incident.proposed_responses, key=lambda p: p.version_number)[-1]
        if incident.proposed_responses
        else None
    )
    has_approved_review = False
    if latest_proposal is not None:
        has_approved_review = any(
            rev.decision == ReviewDecision.APPROVE.value
            and rev.reviewer_id != incident.created_by_id
            for rev in latest_proposal.reviews
        )

    PipelineOrchestrator.assert_human_review_gate(
        IncidentStatus.FINALIZED,
        human_review_approved=has_approved_review
        and current == IncidentStatus.APPROVED_BY_REVIEWER,
    )
    validate_incident_transition(current, IncidentStatus.FINALIZED)

    now = utcnow()
    incident.status = IncidentStatus.FINALIZED.value
    incident.finalized_by_id = actor.id
    incident.finalized_at = now

    evidence_refs = (
        [
            {
                "sop_id": ref.get("sop_id"),
                "version_number": ref.get("version_number"),
                "sop_version_id": ref.get("sop_version_id"),
                "section_number": ref.get("section_number"),
                "chunk_id": ref.get("chunk_id"),
            }
            for ref in (latest_proposal.source_references_json or [])
            if isinstance(ref, dict)
        ]
        if latest_proposal is not None
        else []
    )
    cited_versions = [
        f"{ref['sop_id']}@{ref['version_number']}"
        for ref in evidence_refs
        if ref.get("sop_id") and ref.get("version_number")
    ]
    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="incident.finalized",
        entity_type="incident",
        entity_id=str(incident.id),
        summary=f"Finalized incident {incident.reference_code} after Reviewer approval.",
        before_state={"status": current.value},
        after_state={
            "status": IncidentStatus.FINALIZED.value,
            "proposal_version": latest_proposal.version_number if latest_proposal else None,
            "cited_sops": cited_versions,
            "evidence_references": evidence_refs,
        },
        trace_id=latest_proposal.trace_id if latest_proposal else None,
        provider=ProviderMode(latest_proposal.provider) if latest_proposal else None,
        model=latest_proposal.model if latest_proposal else None,
        commit=False,
    )
    db.commit()
    db.expire_all()
    return resolve_incident(db, str(incident.id))


def close_incident(db: Session, incident_ref: str, *, actor: User) -> Incident:
    """Close a Finalized or Rejected incident."""
    incident = resolve_incident(db, incident_ref)
    if RoleName(actor.role) == RoleName.INCIDENT_OPERATOR:
        ensure_incident_write_access(incident, actor)

    current = IncidentStatus(incident.status)
    validate_incident_transition(current, IncidentStatus.CLOSED)

    incident.status = IncidentStatus.CLOSED.value
    incident.closed_at = utcnow()
    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="incident.closed",
        entity_type="incident",
        entity_id=str(incident.id),
        summary=f"Closed incident {incident.reference_code}.",
        before_state={"status": current.value},
        after_state={"status": IncidentStatus.CLOSED.value},
        commit=False,
    )
    db.commit()
    db.expire_all()
    return resolve_incident(db, str(incident.id))


def get_incident_workflows(
    db: Session, incident_ref: str, *, actor: User
) -> dict[str, object]:
    """Return all WorkflowRuns, AgentExecutions, AgentOutputs, and ProposedResponses."""
    incident = resolve_incident(db, incident_ref)
    ensure_incident_read_access(incident, actor)

    runs = list(
        db.scalars(
            select(WorkflowRun)
            .where(WorkflowRun.incident_id == incident.id)
            .options(
                selectinload(WorkflowRun.executions).selectinload(AgentExecution.output)
            )
            .order_by(WorkflowRun.started_at.asc())
        ).all()
    )

    workflow_items: list[dict[str, object]] = []
    for run in runs:
        workflow_items.append(
            {
                "workflow_run_id": str(run.id),
                "trace_id": run.trace_id,
                "status": run.status,
                "provider": run.provider,
                "model": run.model,
                "is_simulated": run.is_simulated,
                "error_message": run.error_message,
                "started_at": run.started_at.isoformat(),
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
                "executions": [
                    {
                        "id": str(ex.id),
                        "agent_name": ex.agent_name,
                        "step_order": ex.step_order,
                        "attempt_number": ex.attempt_number,
                        "status": ex.status,
                        "provider": ex.provider,
                        "model": ex.model,
                        "is_simulated": ex.is_simulated,
                        "error_type": ex.error_type,
                        "error_message": ex.error_message,
                        "started_at": ex.started_at.isoformat(),
                        "completed_at": (
                            ex.completed_at.isoformat() if ex.completed_at else None
                        ),
                        "output": ex.output.output_json if ex.output else None,
                    }
                    for ex in run.executions
                ],
            }
        )

    return {
        "incident_id": str(incident.id),
        "reference_code": incident.reference_code,
        "status": incident.status,
        "workflow_runs": workflow_items,
        "proposed_responses": [
            to_proposal_detail(p).model_dump(mode="json")
            for p in incident.proposed_responses
        ],
    }


def get_incident_timeline(
    db: Session, incident_ref: str, *, actor: User
) -> list[ActivityTimelineEntry]:
    """Assemble chronological activity timeline across audit, agent, and review records."""
    incident = resolve_incident(db, incident_ref)
    ensure_incident_read_access(incident, actor)

    runs = list(
        db.scalars(
            select(WorkflowRun)
            .where(WorkflowRun.incident_id == incident.id)
            .options(selectinload(WorkflowRun.executions))
        ).all()
    )
    trace_ids = [r.trace_id for r in runs]
    proposal_ids = [str(p.id) for p in incident.proposed_responses]
    workflow_ids = [str(r.id) for r in runs]
    entity_ids = [str(incident.id), *proposal_ids, *workflow_ids]

    audit_filters = [AuditEvent.entity_id.in_(entity_ids)]
    if trace_ids:
        audit_filters.append(AuditEvent.trace_id.in_(trace_ids))
    audit_rows = list(
        db.scalars(select(AuditEvent).where(or_(*audit_filters))).all()
    )

    entries: list[ActivityTimelineEntry] = []
    for ev in audit_rows:
        entries.append(
            ActivityTimelineEntry(
                timestamp=ev.created_at,
                source="audit",
                event_type=ev.action,
                actor_id=ev.actor_id,
                actor_role=ev.actor_role,
                summary=ev.summary,
                details={
                    "entity_type": ev.entity_type,
                    "entity_id": ev.entity_id,
                    "trace_id": ev.trace_id,
                    "provider": ev.provider,
                    "model": ev.model,
                    "after_state": ev.after_state,
                },
            )
        )

    for run in runs:
        for ex in run.executions:
            entries.append(
                ActivityTimelineEntry(
                    timestamp=ex.completed_at or ex.started_at,
                    source="agent_execution",
                    event_type=f"agent.{ex.agent_name}.{ex.status}",
                    summary=(
                        f"Agent '{ex.agent_name}' (step {ex.step_order}, attempt {ex.attempt_number}) "
                        f"finished with status '{ex.status}'."
                    ),
                    details={
                        "trace_id": ex.trace_id,
                        "provider": ex.provider,
                        "model": ex.model,
                        "is_simulated": ex.is_simulated,
                        "error_type": ex.error_type,
                    },
                )
            )

    for rev in incident.reviews:
        entries.append(
            ActivityTimelineEntry(
                timestamp=rev.decided_at,
                source="human_review",
                event_type=f"human_review.{rev.decision}",
                actor_id=rev.reviewer_id,
                actor_role=RoleName.REVIEWER.value,
                summary=(
                    f"Reviewer {rev.reviewer_email} recorded '{rev.decision}': "
                    f"{rev.rationale[:120]}"
                ),
                details={
                    "proposed_response_id": str(rev.proposed_response_id),
                    "decision": rev.decision,
                    "rationale": rev.rationale,
                },
            )
        )

    entries.sort(key=lambda item: item.timestamp)
    return entries
