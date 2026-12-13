"""SOP routes (/api/sops) with strict Administrator-only lifecycle RBAC.

Full SOP authoring, versioning, and PDF export business logic will be added in Phase 4.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies.auth import require_permissions
from app.core.permissions import Permission
from app.db.models.user import User
from app.schemas.sop import SOPApprovalAction, SOPCreate, SOPVersionCreate

router = APIRouter(prefix="/api/sops", tags=["sops"])


def _phase4_not_implemented(operation: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"SOP operation '{operation}' is authorized and scheduled for Phase 4.",
    )


@router.get("")
def list_published_sops(
    _: User = Depends(require_permissions(Permission.SOP_READ_PUBLISHED)),
) -> dict[str, object]:
    """List published SOPs accessible to all authenticated roles."""
    return {"items": [], "scope": "published_only", "phase_target": 4}


@router.get("/all-versions")
def list_all_sop_versions(
    _: User = Depends(require_permissions(Permission.SOP_READ_ALL_VERSIONS)),
) -> dict[str, object]:
    """List all SOP versions (Administrator and Auditor only)."""
    return {"items": [], "scope": "all_versions", "phase_target": 4}


@router.post("", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def create_sop(
    payload: SOPCreate,
    _: User = Depends(require_permissions(Permission.SOP_CREATE)),
) -> None:
    """Create a controlled SOP record (Administrator only)."""
    raise _phase4_not_implemented(f"create:{payload.sop_code}")


@router.put("/{sop_id}", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def edit_sop_draft(
    sop_id: str,
    payload: SOPVersionCreate,
    _: User = Depends(require_permissions(Permission.SOP_EDIT)),
) -> None:
    """Edit an SOP draft version (Administrator only)."""
    raise _phase4_not_implemented(f"edit:{sop_id}:{payload.version_number}")


@router.post("/{sop_id}/review", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def submit_sop_for_review(
    sop_id: str,
    payload: SOPApprovalAction,
    _: User = Depends(require_permissions(Permission.SOP_REVIEW)),
) -> None:
    """Submit an SOP draft into administrative review (Administrator only)."""
    raise _phase4_not_implemented(f"review:{sop_id}:{payload.target_status.value}")


@router.post("/{sop_id}/approve", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def approve_sop(
    sop_id: str,
    payload: SOPApprovalAction,
    _: User = Depends(require_permissions(Permission.SOP_APPROVE)),
) -> None:
    """Approve an SOP version (Administrator only)."""
    raise _phase4_not_implemented(f"approve:{sop_id}:{payload.target_status.value}")


@router.post("/{sop_id}/publish", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def publish_sop(
    sop_id: str,
    payload: SOPApprovalAction,
    _: User = Depends(require_permissions(Permission.SOP_PUBLISH)),
) -> None:
    """Publish an approved SOP version (Administrator only)."""
    raise _phase4_not_implemented(f"publish:{sop_id}:{payload.target_status.value}")


@router.post("/{sop_id}/archive", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def archive_sop(
    sop_id: str,
    payload: SOPApprovalAction,
    _: User = Depends(require_permissions(Permission.SOP_ARCHIVE)),
) -> None:
    """Archive an SOP version (Administrator only)."""
    raise _phase4_not_implemented(f"archive:{sop_id}:{payload.target_status.value}")


@router.get("/{sop_id}/export-pdf", status_code=status.HTTP_501_NOT_IMPLEMENTED)
def export_sop_pdf(
    sop_id: str,
    _: User = Depends(require_permissions(Permission.SOP_EXPORT_PDF)),
) -> None:
    """Export an SOP version to PDF (Administrator only)."""
    raise _phase4_not_implemented(f"export_pdf:{sop_id}")
