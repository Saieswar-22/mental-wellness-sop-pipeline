"""Incident routes (/api/incidents) enforcing RBAC permissions.

Full incident intake and orchestrator execution will be implemented in Phase 6.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies.auth import require_permissions
from app.core.permissions import Permission
from app.db.models.user import User
from app.schemas.incident import IncidentCreate

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


def _phase6_not_implemented(operation: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"Incident operation '{operation}' is authorized and scheduled for Phase 6.",
    )


@router.get("")
def list_incidents(
    _: User = Depends(require_permissions(Permission.INCIDENT_READ)),
) -> dict[str, object]:
    """List incidents within permitted access scope."""
    return {"items": [], "phase_target": 6}


@router.post("", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def create_incident(
    payload: IncidentCreate,
    _: User = Depends(require_permissions(Permission.INCIDENT_CREATE)),
) -> None:
    """Register a synthetic/operational incident (Administrator or Incident Operator)."""
    raise _phase6_not_implemented(f"create:{payload.synthetic_subject_alias}")


@router.post("/{incident_id}/submit", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def submit_incident(
    incident_id: str,
    _: User = Depends(require_permissions(Permission.INCIDENT_SUBMIT)),
) -> None:
    """Submit an incident for workflow processing (Administrator or Incident Operator)."""
    raise _phase6_not_implemented(f"submit:{incident_id}")


@router.post("/{incident_id}/run-workflow", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def run_incident_workflow(
    incident_id: str,
    _: User = Depends(require_permissions(Permission.INCIDENT_RUN_WORKFLOW)),
) -> None:
    """Trigger the AI-assisted procedural workflow (Administrator or Incident Operator)."""
    raise _phase6_not_implemented(f"run_workflow:{incident_id}")
