"""Controlled SOP management routes (/api/sops, /api/sop-versions, /api/sop-references).

All SOP creation, editing, review, approval, publishing, archiving, and PDF
export endpoints are strictly Administrator-only and enforced server-side.
"""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_permissions
from app.core.config import Settings, get_settings
from app.core.permissions import Permission, RoleName, has_permission
from app.db.models.user import User
from app.db.session import get_db
from app.rag.ingestion import ingest_published_sops
from app.schemas.sop import (
    SOPApprovalAction,
    SOPCreate,
    SOPReferenceCreate,
    SOPReferenceResponse,
    SOPSectionData,
    SOPVersionCreate,
    SOPVersionDetail,
)
from app.schemas.workflow import InvalidTransitionError, SOPStatus
from app.services.audit_service import record_audit_event
from app.services.sop_pdf_service import render_sop_version_pdf
from app.services.sop_service import (
    DuplicateSOPCodeError,
    SOPImmutabilityError,
    SOPNotFoundError,
    SOPValidationError,
    add_reference,
    create_draft_version,
    create_sop,
    delete_reference,
    edit_sop_or_create_draft,
    get_sop_version_by_id,
    list_all_sops,
    list_published_sops,
    resolve_sop,
    to_version_detail,
    transition_sop_lifecycle,
    update_version_sections,
)

router = APIRouter(prefix="/api/sops", tags=["sops"])
versions_router = APIRouter(prefix="/api/sop-versions", tags=["sop-versions"])
references_router = APIRouter(prefix="/api/sop-references", tags=["sop-references"])


def _handle_sop_error(exc: Exception) -> HTTPException:
    if isinstance(exc, SOPNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(
        exc, (DuplicateSOPCodeError, SOPImmutabilityError, InvalidTransitionError)
    ):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, SOPValidationError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        )
    raise exc


@router.get("")
def get_published_sops(
    _: User = Depends(require_permissions(Permission.SOP_READ_PUBLISHED)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List active published SOP versions accessible to all authenticated roles."""
    items = [v.model_dump(mode="json") for v in list_published_sops(db)]
    return {"items": items, "scope": "published_only"}


@router.get("/all-versions")
def get_all_sop_versions(
    _: User = Depends(require_permissions(Permission.SOP_READ_ALL_VERSIONS)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List all SOPs and their full version histories (Administrator and Auditor only)."""
    items = [s.model_dump(mode="json") for s in list_all_sops(db)]
    return {"items": items, "scope": "all_versions"}


@router.get("/{sop_ref}/versions")
def get_sop_version_history(
    sop_ref: str,
    _: User = Depends(require_permissions(Permission.SOP_READ_ALL_VERSIONS)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return full version and approval history for an SOP (Administrator and Auditor)."""
    try:
        sop = resolve_sop(db, sop_ref)
    except SOPNotFoundError as exc:
        raise _handle_sop_error(exc) from exc
    versions = [
        to_version_detail(v).model_dump(mode="json")
        for v in sorted(sop.versions, key=lambda item: item.created_at)
    ]
    return {
        "sop_id": str(sop.id),
        "sop_code": sop.sop_code,
        "title": sop.title,
        "owner_department": sop.owner_department,
        "is_archived": sop.is_archived,
        "versions": versions,
    }


@router.get("/{sop_ref}", response_model=SOPVersionDetail)
def get_sop_detail(
    sop_ref: str,
    current_user: User = Depends(require_permissions(Permission.SOP_READ_PUBLISHED)),
    db: Session = Depends(get_db),
) -> SOPVersionDetail:
    """Retrieve active published SOP detail, or latest draft/archived if authorized."""
    try:
        sop = resolve_sop(db, sop_ref)
    except SOPNotFoundError as exc:
        raise _handle_sop_error(exc) from exc

    can_read_all = has_permission(
        RoleName(current_user.role), Permission.SOP_READ_ALL_VERSIONS
    )
    published = next(
        (v for v in reversed(sop.versions) if v.status == SOPStatus.PUBLISHED.value),
        None,
    )
    if published is not None and not can_read_all:
        return to_version_detail(published)
    if not can_read_all:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active published version found for SOP '{sop.sop_code}'.",
        )
    latest = sorted(sop.versions, key=lambda v: v.created_at, reverse=True)[0]
    return to_version_detail(latest)


@router.post("", response_model=SOPVersionDetail, status_code=status.HTTP_201_CREATED)
def create_sop_endpoint(
    payload: SOPCreate,
    current_user: User = Depends(require_permissions(Permission.SOP_CREATE)),
    db: Session = Depends(get_db),
) -> SOPVersionDetail:
    """Create a new controlled SOP with an initial 14-section draft (Administrator only)."""
    try:
        version = create_sop(db, payload, actor=current_user)
        return to_version_detail(version)
    except (DuplicateSOPCodeError, SOPValidationError) as exc:
        raise _handle_sop_error(exc) from exc


@router.put("/{sop_ref}", response_model=SOPVersionDetail)
def edit_sop_draft_endpoint(
    sop_ref: str,
    payload: SOPVersionCreate,
    current_user: User = Depends(require_permissions(Permission.SOP_EDIT)),
    db: Session = Depends(get_db),
) -> SOPVersionDetail:
    """Edit an active draft, or branch a new draft when SOP is published (Administrator only)."""
    try:
        version = edit_sop_or_create_draft(db, sop_ref, payload, actor=current_user)
        return to_version_detail(version)
    except (
        SOPNotFoundError,
        DuplicateSOPCodeError,
        SOPImmutabilityError,
        SOPValidationError,
    ) as exc:
        raise _handle_sop_error(exc) from exc


@router.post(
    "/{sop_ref}/versions",
    response_model=SOPVersionDetail,
    status_code=status.HTTP_201_CREATED,
)
def create_sop_version_endpoint(
    sop_ref: str,
    payload: SOPVersionCreate,
    current_user: User = Depends(require_permissions(Permission.SOP_EDIT)),
    db: Session = Depends(get_db),
) -> SOPVersionDetail:
    """Create a new draft version for an SOP (Administrator only)."""
    try:
        version = create_draft_version(db, sop_ref, payload, actor=current_user)
        return to_version_detail(version)
    except (SOPNotFoundError, DuplicateSOPCodeError, SOPValidationError) as exc:
        raise _handle_sop_error(exc) from exc


@router.post("/{sop_ref}/review", response_model=SOPVersionDetail)
def submit_sop_for_review(
    sop_ref: str,
    payload: SOPApprovalAction,
    current_user: User = Depends(require_permissions(Permission.SOP_REVIEW)),
    db: Session = Depends(get_db),
) -> SOPVersionDetail:
    """Submit a draft SOP version into administrative review (Administrator only)."""
    try:
        version = transition_sop_lifecycle(
            db,
            sop_ref,
            payload,
            expected_targets=(SOPStatus.REVIEW,),
            actor=current_user,
        )
        return to_version_detail(version)
    except (
        SOPNotFoundError,
        InvalidTransitionError,
        SOPValidationError,
    ) as exc:
        raise _handle_sop_error(exc) from exc


@router.post("/{sop_ref}/approve", response_model=SOPVersionDetail)
def approve_sop_endpoint(
    sop_ref: str,
    payload: SOPApprovalAction,
    current_user: User = Depends(require_permissions(Permission.SOP_APPROVE)),
    db: Session = Depends(get_db),
) -> SOPVersionDetail:
    """Approve a reviewed SOP version or return it to draft (Administrator only)."""
    try:
        version = transition_sop_lifecycle(
            db,
            sop_ref,
            payload,
            expected_targets=(SOPStatus.APPROVED, SOPStatus.DRAFT),
            actor=current_user,
        )
        return to_version_detail(version)
    except (SOPNotFoundError, InvalidTransitionError) as exc:
        raise _handle_sop_error(exc) from exc


@router.post("/{sop_ref}/publish", response_model=SOPVersionDetail)
def publish_sop_endpoint(
    sop_ref: str,
    payload: SOPApprovalAction,
    current_user: User = Depends(require_permissions(Permission.SOP_PUBLISH)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SOPVersionDetail:
    """Publish an approved SOP version (Administrator only)."""
    try:
        version = transition_sop_lifecycle(
            db,
            sop_ref,
            payload,
            expected_targets=(SOPStatus.PUBLISHED,),
            actor=current_user,
        )
        if settings.rag_auto_sync_on_publish:
            ingest_published_sops(
                db,
                settings=settings,
                actor=current_user,
                target_version_id=version.id,
                job_type="sync_on_publish",
            )
            version = get_sop_version_by_id(db, version.id)
        return to_version_detail(version)
    except (SOPNotFoundError, InvalidTransitionError) as exc:
        raise _handle_sop_error(exc) from exc


@router.post("/{sop_ref}/archive", response_model=SOPVersionDetail)
def archive_sop_endpoint(
    sop_ref: str,
    payload: SOPApprovalAction,
    current_user: User = Depends(require_permissions(Permission.SOP_ARCHIVE)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SOPVersionDetail:
    """Archive a published SOP version (Administrator only)."""
    try:
        version = transition_sop_lifecycle(
            db,
            sop_ref,
            payload,
            expected_targets=(SOPStatus.ARCHIVED,),
            actor=current_user,
        )
        if settings.rag_auto_sync_on_publish:
            ingest_published_sops(
                db,
                settings=settings,
                actor=current_user,
                job_type="sync_on_archive",
            )
            version = get_sop_version_by_id(db, version.id)
        return to_version_detail(version)
    except (SOPNotFoundError, InvalidTransitionError) as exc:
        raise _handle_sop_error(exc) from exc


@router.get("/{sop_ref}/export-pdf")
def export_sop_pdf_endpoint(
    sop_ref: str,
    version_id: Optional[UUID] = None,
    current_user: User = Depends(require_permissions(Permission.SOP_EXPORT_PDF)),
    db: Session = Depends(get_db),
) -> Response:
    """Export an SOP version to PDF with metadata, 14 sections, references, and approvals."""
    try:
        if version_id is not None:
            version = get_sop_version_by_id(db, version_id)
        else:
            sop = resolve_sop(db, sop_ref)
            published = next(
                (v for v in reversed(sop.versions) if v.status == SOPStatus.PUBLISHED.value),
                None,
            )
            target = (
                published
                or sorted(sop.versions, key=lambda v: v.created_at, reverse=True)[0]
            )
            version = get_sop_version_by_id(db, target.id)
    except SOPNotFoundError as exc:
        raise _handle_sop_error(exc) from exc

    detail = to_version_detail(version)
    pdf_bytes = render_sop_version_pdf(detail)
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=RoleName(current_user.role),
        action="sop.exported_pdf",
        entity_type="sop_version",
        entity_id=str(detail.id),
        summary=f"Exported {detail.sop_code} v{detail.version_number} ({detail.status.value}) to PDF.",
    )
    filename = f"{detail.sop_code}-v{detail.version_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@versions_router.get("/{version_id}", response_model=SOPVersionDetail)
def get_sop_version_detail(
    version_id: UUID,
    current_user: User = Depends(require_permissions(Permission.SOP_READ_PUBLISHED)),
    db: Session = Depends(get_db),
) -> SOPVersionDetail:
    """Retrieve a specific SOP version (supports historical published/archived lookups)."""
    try:
        version = get_sop_version_by_id(db, version_id)
    except SOPNotFoundError as exc:
        raise _handle_sop_error(exc) from exc

    can_read_all = has_permission(
        RoleName(current_user.role), Permission.SOP_READ_ALL_VERSIONS
    )
    if (
        version.status not in (SOPStatus.PUBLISHED.value, SOPStatus.ARCHIVED.value)
        and not can_read_all
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view unpublished SOP drafts.",
        )
    return to_version_detail(version)


@versions_router.put("/{version_id}/sections", response_model=SOPVersionDetail)
def update_sop_version_sections_endpoint(
    version_id: UUID,
    sections: list[SOPSectionData],
    current_user: User = Depends(require_permissions(Permission.SOP_EDIT)),
    db: Session = Depends(get_db),
) -> SOPVersionDetail:
    """Update structured sections on a draft SOP version (Administrator only)."""
    try:
        updated = update_version_sections(
            db, version_id, sections, actor=current_user
        )
        return to_version_detail(updated)
    except (SOPNotFoundError, SOPImmutabilityError, SOPValidationError) as exc:
        raise _handle_sop_error(exc) from exc


@references_router.post(
    "/{version_id}",
    response_model=SOPReferenceResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_sop_reference_endpoint(
    version_id: UUID,
    payload: SOPReferenceCreate,
    current_user: User = Depends(require_permissions(Permission.SOP_EDIT)),
    db: Session = Depends(get_db),
) -> SOPReferenceResponse:
    """Add an authoritative reference to a draft SOP version (Administrator only)."""
    try:
        ref = add_reference(db, version_id, payload, actor=current_user)
        return SOPReferenceResponse.model_validate(ref)
    except (SOPNotFoundError, SOPImmutabilityError) as exc:
        raise _handle_sop_error(exc) from exc


@references_router.delete("/{reference_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sop_reference_endpoint(
    reference_id: UUID,
    current_user: User = Depends(require_permissions(Permission.SOP_EDIT)),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a reference from a draft SOP version (Administrator only)."""
    try:
        delete_reference(db, reference_id, actor=current_user)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except (SOPNotFoundError, SOPImmutabilityError) as exc:
        raise _handle_sop_error(exc) from exc
