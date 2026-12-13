"""Business logic for controlled SOP creation, 14-section editing, versioning, and lifecycle."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.permissions import RoleName
from app.db.models.sop import SOP, SOPApproval, SOPReference, SOPSection, SOPVersion
from app.db.models.user import User
from app.schemas.agents import RetrievedPassage
from app.schemas.common import SourceReference
from app.schemas.sop import (
    STANDARD_SOP_SECTIONS,
    SOPApprovalAction,
    SOPApprovalResponse,
    SOPCreate,
    SOPReferenceCreate,
    SOPReferenceResponse,
    SOPSectionData,
    SOPSummaryResponse,
    SOPVersionCreate,
    SOPVersionDetail,
    SOPVersionSummary,
)
from app.schemas.workflow import InvalidTransitionError, SOPStatus, validate_sop_transition
from app.services.audit_service import record_audit_event


class SOPNotFoundError(LookupError):
    """Raised when an SOP, SOPVersion, or SOPReference cannot be found."""


class DuplicateSOPCodeError(ValueError):
    """Raised when attempting to register an existing SOP code or duplicate version."""


class SOPImmutabilityError(ValueError):
    """Raised when attempting to modify a non-draft (e.g. published/archived) version."""


class SOPValidationError(ValueError):
    """Raised when SOP section structure or review preconditions are invalid."""


def utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


def _normalize_sections(
    supplied: list[SOPSectionData],
    *,
    fallback_sections: Optional[list[SOPSection]] = None,
) -> list[SOPSectionData]:
    """Validate and expand sections into the full 14-section controlled template."""
    seen: set[int] = set()
    by_number: dict[int, SOPSectionData] = {}
    for item in supplied:
        if item.section_number in seen:
            raise SOPValidationError(
                f"Duplicate section_number {item.section_number}."
            )
        seen.add(item.section_number)
        by_number[item.section_number] = item

    fallback_by_num = {
        sec.section_number: sec for sec in (fallback_sections or [])
    }

    normalized: list[SOPSectionData] = []
    for idx, standard_title in enumerate(STANDARD_SOP_SECTIONS, start=1):
        if idx in by_number:
            normalized.append(by_number[idx])
        elif idx in fallback_by_num:
            fb = fallback_by_num[idx]
            normalized.append(
                SOPSectionData(
                    section_number=idx,
                    title=fb.title,
                    content=fb.content,
                )
            )
        else:
            normalized.append(
                SOPSectionData(
                    section_number=idx,
                    title=standard_title,
                    content="",
                )
            )
    return normalized


def resolve_sop(db: Session, sop_ref: str) -> SOP:
    """Resolve an SOP by UUID or controlled sop_code (e.g. MW-001)."""
    stmt = select(SOP).options(
        selectinload(SOP.versions).selectinload(SOPVersion.sections),
        selectinload(SOP.versions).selectinload(SOPVersion.references),
        selectinload(SOP.versions).selectinload(SOPVersion.approvals),
    )
    try:
        sop_uuid = UUID(sop_ref)
        sop = db.scalar(stmt.where(SOP.id == sop_uuid))
    except ValueError:
        sop = db.scalar(stmt.where(SOP.sop_code == sop_ref.strip().upper()))
    if sop is None:
        raise SOPNotFoundError(f"SOP '{sop_ref}' not found.")
    return sop


def get_sop_version_by_id(db: Session, version_id: UUID) -> SOPVersion:
    """Fetch a single SOPVersion with parent SOP, sections, references, and approvals."""
    stmt = (
        select(SOPVersion)
        .where(SOPVersion.id == version_id)
        .options(
            selectinload(SOPVersion.sop),
            selectinload(SOPVersion.sections),
            selectinload(SOPVersion.references),
            selectinload(SOPVersion.approvals),
        )
    )
    version = db.scalar(stmt)
    if version is None:
        raise SOPNotFoundError(f"SOP version '{version_id}' not found.")
    return version


def to_version_summary(version: SOPVersion) -> SOPVersionSummary:
    """Map an SOPVersion ORM object to SOPVersionSummary."""
    return SOPVersionSummary(
        id=version.id,
        sop_id=version.sop_id,
        sop_code=version.sop.sop_code,
        title=version.sop.title,
        owner_department=version.sop.owner_department,
        version_number=version.version_number,
        status=SOPStatus(version.status),
        effective_date=version.effective_date,
        review_date=version.review_date,
        change_summary=version.change_summary,
        rag_index_status=version.rag_index_status,
        created_at=version.created_at,
        updated_at=version.updated_at,
        published_at=version.published_at,
        archived_at=version.archived_at,
    )


def to_version_detail(version: SOPVersion) -> SOPVersionDetail:
    """Map an SOPVersion ORM object to SOPVersionDetail."""
    return SOPVersionDetail(
        id=version.id,
        sop_id=version.sop_id,
        sop_code=version.sop.sop_code,
        title=version.sop.title,
        owner_department=version.sop.owner_department,
        version_number=version.version_number,
        status=SOPStatus(version.status),
        effective_date=version.effective_date,
        review_date=version.review_date,
        change_summary=version.change_summary,
        sections=[
            SOPSectionData(
                section_number=sec.section_number,
                title=sec.title,
                content=sec.content,
            )
            for sec in sorted(version.sections, key=lambda s: s.section_number)
        ],
        references=[
            SOPReferenceResponse(
                id=ref.id,
                sop_version_id=ref.sop_version_id,
                title=ref.title,
                publisher=ref.publisher,
                publication_date=ref.publication_date,
                url=ref.url,
                exact_location=ref.exact_location,
            )
            for ref in version.references
        ],
        approvals=[
            SOPApprovalResponse(
                id=app.id,
                sop_version_id=app.sop_version_id,
                actor_id=app.actor_id,
                actor_email=app.actor_email,
                from_status=SOPStatus(app.from_status),
                to_status=SOPStatus(app.to_status),
                decision=app.decision,
                comment=app.comment,
                decided_at=app.decided_at,
            )
            for app in sorted(version.approvals, key=lambda a: a.decided_at)
        ],
        rag_index_status=version.rag_index_status,
        created_at=version.created_at,
        updated_at=version.updated_at,
        published_at=version.published_at,
        archived_at=version.archived_at,
    )


def create_sop(
    db: Session,
    payload: SOPCreate,
    *,
    actor: User,
    initial_version_number: str = "1.0",
) -> SOPVersion:
    """Create a new controlled SOP along with an initial 14-section draft version."""
    code = payload.sop_code.strip().upper()
    existing = db.scalar(select(SOP).where(SOP.sop_code == code))
    if existing is not None:
        raise DuplicateSOPCodeError(f"SOP with code '{code}' already exists.")

    sop = SOP(
        sop_code=code,
        title=payload.title.strip(),
        owner_department=payload.owner_department.strip(),
        is_archived=False,
        created_by_id=actor.id,
    )
    db.add(sop)
    db.flush()

    version = SOPVersion(
        sop_id=sop.id,
        version_number=initial_version_number,
        status=SOPStatus.DRAFT.value,
        change_summary="Initial draft created.",
        created_by_id=actor.id,
    )
    db.add(version)
    db.flush()

    for idx, title in enumerate(STANDARD_SOP_SECTIONS, start=1):
        db.add(
            SOPSection(
                sop_version_id=version.id,
                section_number=idx,
                title=title,
                content="",
            )
        )

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="sop.created",
        entity_type="sop",
        entity_id=code,
        summary=f"Created SOP '{code}' ({sop.title}) with draft v{initial_version_number}.",
        after_state={"sop_code": code, "version": initial_version_number, "status": "draft"},
        commit=False,
    )
    db.commit()
    db.expire_all()
    return get_sop_version_by_id(db, version.id)


def _select_target_version_for_lifecycle(
    sop: SOP, *, allowed_source_statuses: tuple[SOPStatus, ...]
) -> SOPVersion:
    """Pick the most recent version matching allowed_source_statuses, or latest version."""
    versions_desc = sorted(sop.versions, key=lambda v: v.created_at, reverse=True)
    for ver in versions_desc:
        if SOPStatus(ver.status) in allowed_source_statuses:
            return ver
    if not versions_desc:
        raise SOPNotFoundError(f"SOP '{sop.sop_code}' has no versions.")
    return versions_desc[0]


def edit_sop_or_create_draft(
    db: Session,
    sop_ref: str,
    payload: SOPVersionCreate,
    *,
    actor: User,
) -> SOPVersion:
    """Edit an existing draft version, or branch a new draft when SOP is published.

    Rejects attempts to mutate an existing non-draft version (e.g. published,
    archived, review, approved).
    """
    sop = resolve_sop(db, sop_ref)
    matching = next(
        (v for v in sop.versions if v.version_number == payload.version_number),
        None,
    )

    if matching is not None:
        if matching.status != SOPStatus.DRAFT.value:
            raise SOPImmutabilityError(
                f"SOP '{sop.sop_code}' version '{matching.version_number}' is "
                f"'{matching.status}' and immutable. Create a new draft version instead."
            )
        return _apply_draft_updates(db, sop, matching, payload, actor=actor)

    # Check if there is an existing draft version to edit when version_number matches
    # or if SOP has only published/approved/archived versions -> create new draft!
    existing_draft = next(
        (v for v in sop.versions if v.status == SOPStatus.DRAFT.value),
        None,
    )
    if existing_draft is not None:
        raise DuplicateSOPCodeError(
            f"SOP '{sop.sop_code}' already has active draft '{existing_draft.version_number}'. "
            "Edit that draft or submit it before creating another version number."
        )

    return create_draft_version(db, sop.sop_code, payload, actor=actor)


def create_draft_version(
    db: Session,
    sop_ref: str,
    payload: SOPVersionCreate,
    *,
    actor: User,
) -> SOPVersion:
    """Create a new draft version, cloning sections/references from latest version."""
    sop = resolve_sop(db, sop_ref)
    if any(v.version_number == payload.version_number for v in sop.versions):
        raise DuplicateSOPCodeError(
            f"Version '{payload.version_number}' already exists for SOP '{sop.sop_code}'."
        )

    source_version = _select_target_version_for_lifecycle(
        sop,
        allowed_source_statuses=(SOPStatus.PUBLISHED, SOPStatus.ARCHIVED),
    )

    new_version = SOPVersion(
        sop_id=sop.id,
        version_number=payload.version_number.strip(),
        status=SOPStatus.DRAFT.value,
        effective_date=payload.effective_date,
        review_date=payload.review_date,
        change_summary=payload.change_summary or f"New draft branched from v{source_version.version_number}.",
        created_by_id=actor.id,
    )
    db.add(new_version)
    db.flush()

    normalized_sections = _normalize_sections(
        payload.sections,
        fallback_sections=source_version.sections if source_version else None,
    )
    for sec in normalized_sections:
        db.add(
            SOPSection(
                sop_version_id=new_version.id,
                section_number=sec.section_number,
                title=sec.title,
                content=sec.content,
            )
        )

    refs_to_add = payload.references
    if refs_to_add:
        for ref in refs_to_add:
            db.add(
                SOPReference(
                    sop_version_id=new_version.id,
                    title=ref.title,
                    publisher=ref.publisher,
                    publication_date=ref.publication_date,
                    url=ref.url,
                    exact_location=ref.exact_location,
                )
            )
    elif source_version is not None:
        for ref in source_version.references:
            db.add(
                SOPReference(
                    sop_version_id=new_version.id,
                    title=ref.title,
                    publisher=ref.publisher,
                    publication_date=ref.publication_date,
                    url=ref.url,
                    exact_location=ref.exact_location,
                )
            )

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="sop.version_created",
        entity_type="sop_version",
        entity_id=str(new_version.id),
        summary=f"Created draft version '{new_version.version_number}' for SOP '{sop.sop_code}'.",
        after_state={
            "sop_code": sop.sop_code,
            "version_number": new_version.version_number,
            "status": SOPStatus.DRAFT.value,
        },
        commit=False,
    )
    db.commit()
    db.expire_all()
    return get_sop_version_by_id(db, new_version.id)


def _apply_draft_updates(
    db: Session,
    sop: SOP,
    draft: SOPVersion,
    payload: SOPVersionCreate,
    *,
    actor: User,
) -> SOPVersion:
    if draft.status != SOPStatus.DRAFT.value:
        raise SOPImmutabilityError(
            f"Version '{draft.version_number}' is '{draft.status}' and cannot be modified."
        )

    if payload.effective_date is not None:
        draft.effective_date = payload.effective_date
    if payload.review_date is not None:
        draft.review_date = payload.review_date
    if payload.change_summary is not None:
        draft.change_summary = payload.change_summary

    if payload.sections:
        normalized = _normalize_sections(
            payload.sections, fallback_sections=draft.sections
        )
        existing_by_num = {s.section_number: s for s in draft.sections}
        for sec in normalized:
            target_sec = existing_by_num.get(sec.section_number)
            if target_sec is None:
                db.add(
                    SOPSection(
                        sop_version_id=draft.id,
                        section_number=sec.section_number,
                        title=sec.title,
                        content=sec.content,
                    )
                )
            else:
                target_sec.title = sec.title
                target_sec.content = sec.content

    if payload.references:
        for existing_ref in list(draft.references):
            db.delete(existing_ref)
        db.flush()
        for ref in payload.references:
            db.add(
                SOPReference(
                    sop_version_id=draft.id,
                    title=ref.title,
                    publisher=ref.publisher,
                    publication_date=ref.publication_date,
                    url=ref.url,
                    exact_location=ref.exact_location,
                )
            )

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="sop.draft_updated",
        entity_type="sop_version",
        entity_id=str(draft.id),
        summary=f"Updated draft v{draft.version_number} of SOP '{sop.sop_code}'.",
        after_state={
            "sop_code": sop.sop_code,
            "version_number": draft.version_number,
            "status": draft.status,
        },
        commit=False,
    )
    db.commit()
    db.expire_all()
    return get_sop_version_by_id(db, draft.id)


def update_version_sections(
    db: Session,
    version_id: UUID,
    sections: list[SOPSectionData],
    *,
    actor: User,
) -> SOPVersion:
    """Update structured sections of a draft SOPVersion."""
    version = get_sop_version_by_id(db, version_id)
    if version.status != SOPStatus.DRAFT.value:
        raise SOPImmutabilityError(
            f"SOP version '{version.version_number}' is '{version.status}' and immutable."
        )

    normalized = _normalize_sections(sections, fallback_sections=version.sections)
    existing_by_num = {s.section_number: s for s in version.sections}
    for sec in normalized:
        target = existing_by_num.get(sec.section_number)
        if target is None:
            db.add(
                SOPSection(
                    sop_version_id=version.id,
                    section_number=sec.section_number,
                    title=sec.title,
                    content=sec.content,
                )
            )
        else:
            target.title = sec.title
            target.content = sec.content

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="sop.sections_updated",
        entity_type="sop_version",
        entity_id=str(version.id),
        summary=f"Updated structured sections on {version.sop.sop_code} v{version.version_number}.",
        commit=False,
    )
    db.commit()
    db.expire_all()
    return get_sop_version_by_id(db, version.id)


def add_reference(
    db: Session,
    version_id: UUID,
    payload: SOPReferenceCreate,
    *,
    actor: User,
) -> SOPReference:
    """Attach an authoritative reference to a draft SOPVersion."""
    version = get_sop_version_by_id(db, version_id)
    if version.status != SOPStatus.DRAFT.value:
        raise SOPImmutabilityError(
            f"Cannot modify references on non-draft version '{version.version_number}' ({version.status})."
        )

    ref = SOPReference(
        sop_version_id=version.id,
        title=payload.title.strip(),
        publisher=payload.publisher.strip(),
        publication_date=payload.publication_date,
        url=payload.url,
        exact_location=payload.exact_location.strip(),
    )
    db.add(ref)
    db.flush()

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="sop.reference_added",
        entity_type="sop_reference",
        entity_id=str(ref.id),
        summary=f"Added reference '{ref.title}' to {version.sop.sop_code} v{version.version_number}.",
        commit=False,
    )
    db.commit()
    db.refresh(ref)
    return ref


def delete_reference(db: Session, reference_id: UUID, *, actor: User) -> None:
    """Remove a reference from a draft SOPVersion."""
    ref = db.get(SOPReference, reference_id)
    if ref is None:
        raise SOPNotFoundError(f"SOP reference '{reference_id}' not found.")
    version = get_sop_version_by_id(db, ref.sop_version_id)
    if version.status != SOPStatus.DRAFT.value:
        raise SOPImmutabilityError(
            f"Cannot delete references on non-draft version '{version.version_number}' ({version.status})."
        )

    ref_title = ref.title
    db.delete(ref)
    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action="sop.reference_removed",
        entity_type="sop_reference",
        entity_id=str(reference_id),
        summary=f"Removed reference '{ref_title}' from {version.sop.sop_code} v{version.version_number}.",
        commit=False,
    )
    db.commit()


def transition_sop_lifecycle(
    db: Session,
    sop_ref: str,
    action: SOPApprovalAction,
    *,
    expected_targets: tuple[SOPStatus, ...],
    actor: User,
    version_id: Optional[UUID] = None,
) -> SOPVersion:
    """Transition an SOPVersion across Draft -> Review -> Approved -> Published -> Archived."""
    if action.target_status not in expected_targets:
        allowed_txt = ", ".join(s.value for s in expected_targets)
        raise InvalidTransitionError(
            f"Endpoint expects target_status in [{allowed_txt}], got '{action.target_status.value}'."
        )

    if version_id is not None:
        version = get_sop_version_by_id(db, version_id)
        sop = version.sop
    else:
        sop = resolve_sop(db, sop_ref)
        source_map = {
            SOPStatus.REVIEW: (SOPStatus.DRAFT, SOPStatus.APPROVED),
            SOPStatus.DRAFT: (SOPStatus.REVIEW,),
            SOPStatus.APPROVED: (SOPStatus.REVIEW,),
            SOPStatus.PUBLISHED: (SOPStatus.APPROVED,),
            SOPStatus.ARCHIVED: (SOPStatus.PUBLISHED,),
        }
        version = _select_target_version_for_lifecycle(
            sop,
            allowed_source_statuses=source_map[action.target_status],
        )

    current_status = SOPStatus(version.status)
    validate_sop_transition(current_status, action.target_status)

    if action.target_status == SOPStatus.REVIEW:
        has_content = any(sec.content.strip() for sec in version.sections)
        if not has_content:
            raise SOPValidationError(
                "At least one SOP section must contain content before submitting for review."
            )

    now = utcnow()
    if action.target_status == SOPStatus.PUBLISHED:
        # Archive any previously published version of the same SOP so only one is active.
        for other in sop.versions:
            if other.id != version.id and other.status == SOPStatus.PUBLISHED.value:
                other.status = SOPStatus.ARCHIVED.value
                other.archived_at = now
                db.add(
                    SOPApproval(
                        sop_version_id=other.id,
                        actor_id=actor.id,
                        actor_email=actor.email,
                        from_status=SOPStatus.PUBLISHED.value,
                        to_status=SOPStatus.ARCHIVED.value,
                        decision="superseded",
                        comment=f"Superseded by publication of version {version.version_number}.",
                        decided_at=now,
                    )
                )
        version.published_at = now
        sop.is_archived = False

    if action.target_status == SOPStatus.ARCHIVED:
        version.archived_at = now
        has_other_published = any(
            v.id != version.id and v.status == SOPStatus.PUBLISHED.value
            for v in sop.versions
        )
        if not has_other_published:
            sop.is_archived = True

    version.status = action.target_status.value
    decision_label = {
        SOPStatus.REVIEW: "submitted_for_review",
        SOPStatus.DRAFT: "returned_to_draft",
        SOPStatus.APPROVED: "approved",
        SOPStatus.PUBLISHED: "published",
        SOPStatus.ARCHIVED: "archived",
    }[action.target_status]

    db.add(
        SOPApproval(
            sop_version_id=version.id,
            actor_id=actor.id,
            actor_email=actor.email,
            from_status=current_status.value,
            to_status=action.target_status.value,
            decision=decision_label,
            comment=action.comment.strip(),
            decided_at=now,
        )
    )

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_role=RoleName(actor.role),
        action=f"sop.{decision_label}",
        entity_type="sop_version",
        entity_id=str(version.id),
        summary=f"SOP {sop.sop_code} v{version.version_number}: {current_status.value} -> {action.target_status.value}.",
        before_state={"status": current_status.value},
        after_state={"status": action.target_status.value, "comment": action.comment.strip()},
        commit=False,
    )
    db.commit()
    db.expire_all()
    return get_sop_version_by_id(db, version.id)


def list_published_sops(db: Session) -> list[SOPVersionDetail]:
    """Return active published SOP versions eligible for new workflows."""
    stmt = (
        select(SOPVersion)
        .join(SOP, SOPVersion.sop_id == SOP.id)
        .where(
            SOP.is_archived.is_(False),
            SOPVersion.status == SOPStatus.PUBLISHED.value,
        )
        .options(
            selectinload(SOPVersion.sop),
            selectinload(SOPVersion.sections),
            selectinload(SOPVersion.references),
            selectinload(SOPVersion.approvals),
        )
        .order_by(SOP.sop_code.asc())
    )
    return [to_version_detail(v) for v in db.scalars(stmt).all()]


def list_all_sops(db: Session) -> list[SOPSummaryResponse]:
    """Return all SOPs and their full version histories (Admin & Auditor)."""
    stmt = (
        select(SOP)
        .options(selectinload(SOP.versions).selectinload(SOPVersion.sop))
        .order_by(SOP.sop_code.asc())
    )
    results: list[SOPSummaryResponse] = []
    for sop in db.scalars(stmt).all():
        results.append(
            SOPSummaryResponse(
                id=sop.id,
                sop_code=sop.sop_code,
                title=sop.title,
                owner_department=sop.owner_department,
                is_archived=sop.is_archived,
                created_at=sop.created_at,
                updated_at=sop.updated_at,
                versions=[
                    to_version_summary(v)
                    for v in sorted(sop.versions, key=lambda ver: ver.created_at)
                ],
            )
        )
    return results


def get_published_sop_passages(db: Session) -> list[RetrievedPassage]:
    """Provide published SOP sections as RetrievedPassage objects for retrieval integration.

    Only active, published SOP versions are returned; draft and archived versions
    are strictly excluded.
    """
    published_versions = list_published_sops(db)
    passages: list[RetrievedPassage] = []
    for ver in published_versions:
        for sec in ver.sections:
            if not sec.content.strip():
                continue
            passages.append(
                RetrievedPassage(
                    reference=SourceReference(
                        sop_id=ver.sop_code,
                        sop_title=ver.title,
                        sop_version_id=ver.id,
                        version_number=ver.version_number,
                        section_number=str(sec.section_number),
                        section_title=sec.title,
                        chunk_id=f"{ver.sop_code.lower()}-v{ver.version_number}-sec{sec.section_number}",
                        excerpt=sec.content[:240],
                    ),
                    content=sec.content,
                    match_reason="Active published SOP section",
                )
            )
    return passages
