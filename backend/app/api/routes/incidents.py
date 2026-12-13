"""Incident workflow routes (/api/incidents) enforcing RBAC and human review gates."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_permissions
from app.core.config import Settings, get_settings
from app.core.permissions import Permission
from app.db.models.user import User
from app.db.session import get_db
from app.orchestration.orchestrator import HumanReviewGateError
from app.providers.base import ProviderConfigurationError
from app.schemas.incident import (
    ActivityTimelineEntry,
    IncidentCreate,
    IncidentDetail,
    IncidentSubmitRequest,
    IncidentUpdate,
)
from app.schemas.workflow import IncidentStatus, InvalidTransitionError
from app.services.incident_service import (
    IncidentAccessDeniedError,
    IncidentNotFoundError,
    IncidentStateError,
    close_incident,
    create_incident,
    ensure_incident_read_access,
    finalize_incident,
    get_incident_timeline,
    get_incident_workflows,
    list_incidents,
    resolve_incident,
    submit_and_process_incident,
    to_incident_detail,
    to_incident_summary,
    to_proposal_detail,
    update_incident,
)

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


def _handle_incident_error(exc: Exception) -> HTTPException:
    if isinstance(exc, IncidentNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, (IncidentAccessDeniedError, HumanReviewGateError)):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, (IncidentStateError, InvalidTransitionError)):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, ProviderConfigurationError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        )
    raise exc


@router.get("")
def list_incidents_endpoint(
    status_filter: Optional[IncidentStatus] = None,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List incidents within permitted role/ownership scope."""
    rows = list_incidents(
        db,
        actor=current_user,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    items = [to_incident_summary(inc).model_dump(mode="json") for inc in rows]
    return {"items": items, "total": len(items)}


@router.post("", response_model=IncidentDetail, status_code=status.HTTP_201_CREATED)
def create_incident_endpoint(
    payload: IncidentCreate,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_CREATE)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    """Register a new synthetic/operational incident in Draft status."""
    incident = create_incident(db, payload, actor=current_user)
    return to_incident_detail(incident)


@router.get("/{incident_ref}", response_model=IncidentDetail)
def get_incident_detail_endpoint(
    incident_ref: str,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    """Retrieve full incident detail within permitted role/ownership scope."""
    try:
        incident = resolve_incident(db, incident_ref)
        ensure_incident_read_access(incident, current_user)
        return to_incident_detail(incident)
    except (IncidentNotFoundError, IncidentAccessDeniedError) as exc:
        raise _handle_incident_error(exc) from exc


@router.put("/{incident_ref}", response_model=IncidentDetail)
def update_incident_endpoint(
    incident_ref: str,
    payload: IncidentUpdate,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_UPDATE_OWN)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    """Update permitted draft, needs_information, or revision_requested fields."""
    try:
        updated = update_incident(db, incident_ref, payload, actor=current_user)
        return to_incident_detail(updated)
    except (
        IncidentNotFoundError,
        IncidentAccessDeniedError,
        IncidentStateError,
    ) as exc:
        raise _handle_incident_error(exc) from exc


@router.post("/{incident_ref}/submit")
def submit_incident_endpoint(
    incident_ref: str,
    payload: IncidentSubmitRequest | None = None,
    current_user: User = Depends(
        require_permissions(Permission.INCIDENT_SUBMIT, Permission.INCIDENT_RUN_WORKFLOW)
    ),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Submit an incident and run the 5-agent + FAISS RAG pipeline."""
    opts = payload or IncidentSubmitRequest()
    try:
        incident, run_result, proposal = submit_and_process_incident(
            db,
            incident_ref,
            actor=current_user,
            settings=settings,
            pause_on_needs_info=opts.pause_on_needs_info,
            scenario_hint=opts.scenario_hint,
        )
        return {
            "incident": to_incident_detail(incident).model_dump(mode="json"),
            "workflow_result": run_result.model_dump(mode="json"),
            "proposed_response": (
                to_proposal_detail(proposal).model_dump(mode="json")
                if proposal is not None
                else None
            ),
        }
    except (
        IncidentNotFoundError,
        IncidentAccessDeniedError,
        IncidentStateError,
        InvalidTransitionError,
        ProviderConfigurationError,
    ) as exc:
        raise _handle_incident_error(exc) from exc


@router.post("/{incident_ref}/run-workflow")
def run_incident_workflow_endpoint(
    incident_ref: str,
    payload: IncidentSubmitRequest | None = None,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_RUN_WORKFLOW)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Trigger or retry the AI-assisted procedural workflow for an incident."""
    opts = payload or IncidentSubmitRequest()
    try:
        incident, run_result, proposal = submit_and_process_incident(
            db,
            incident_ref,
            actor=current_user,
            settings=settings,
            pause_on_needs_info=opts.pause_on_needs_info,
            scenario_hint=opts.scenario_hint,
        )
        return {
            "incident": to_incident_detail(incident).model_dump(mode="json"),
            "workflow_result": run_result.model_dump(mode="json"),
            "proposed_response": (
                to_proposal_detail(proposal).model_dump(mode="json")
                if proposal is not None
                else None
            ),
        }
    except (
        IncidentNotFoundError,
        IncidentAccessDeniedError,
        IncidentStateError,
        InvalidTransitionError,
        ProviderConfigurationError,
    ) as exc:
        raise _handle_incident_error(exc) from exc


@router.get("/{incident_ref}/workflows")
def get_incident_workflows_endpoint(
    incident_ref: str,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Retrieve persisted workflow runs, agent executions, outputs, and proposals."""
    try:
        return get_incident_workflows(db, incident_ref, actor=current_user)
    except (IncidentNotFoundError, IncidentAccessDeniedError) as exc:
        raise _handle_incident_error(exc) from exc


@router.get("/{incident_ref}/timeline", response_model=list[ActivityTimelineEntry])
def get_incident_timeline_endpoint(
    incident_ref: str,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> list[ActivityTimelineEntry]:
    """Retrieve chronological activity timeline for an incident."""
    try:
        return get_incident_timeline(db, incident_ref, actor=current_user)
    except (IncidentNotFoundError, IncidentAccessDeniedError) as exc:
        raise _handle_incident_error(exc) from exc


@router.post("/{incident_ref}/finalize", response_model=IncidentDetail)
def finalize_incident_endpoint(
    incident_ref: str,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_FINALIZE)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    """Finalize an incident strictly after authorized human Reviewer approval."""
    try:
        incident = finalize_incident(db, incident_ref, actor=current_user)
        return to_incident_detail(incident)
    except (
        IncidentNotFoundError,
        IncidentAccessDeniedError,
        HumanReviewGateError,
        InvalidTransitionError,
    ) as exc:
        raise _handle_incident_error(exc) from exc


@router.post("/{incident_ref}/close", response_model=IncidentDetail)
def close_incident_endpoint(
    incident_ref: str,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_FINALIZE)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    """Close a finalized or rejected incident."""
    try:
        incident = close_incident(db, incident_ref, actor=current_user)
        return to_incident_detail(incident)
    except (
        IncidentNotFoundError,
        IncidentAccessDeniedError,
        InvalidTransitionError,
    ) as exc:
        raise _handle_incident_error(exc) from exc
