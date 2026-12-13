"""Administrator-only RAG management routes (/api/rag)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_permissions
from app.core.config import Settings, get_settings
from app.core.permissions import Permission
from app.db.models.sop import SOP, SOPVersion
from app.db.models.user import User
from app.db.session import get_db
from app.rag.ingestion import (
    build_storage_backend,
    get_rag_status,
    ingest_published_sops,
    list_index_jobs,
)
from app.rag.vector_store import FAISSVectorStore
from app.schemas.rag import (
    RAGIndexStatusResponse,
    RAGIndexTriggerRequest,
    RAGIntegrityReport,
    SOPIndexJobResponse,
)

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.get("/status", response_model=RAGIndexStatusResponse)
def get_rag_index_status(
    _: User = Depends(require_permissions(Permission.RAG_MANAGE)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RAGIndexStatusResponse:
    """Return active FAISS index status, model config, and latest job (Administrator only)."""
    return get_rag_status(db, settings=settings)


@router.post("/index", response_model=SOPIndexJobResponse)
def trigger_rag_indexing(
    payload: RAGIndexTriggerRequest | None = None,
    current_user: User = Depends(require_permissions(Permission.RAG_MANAGE)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SOPIndexJobResponse:
    """Index active published SOP versions into FAISS (Administrator only)."""
    target_id = payload.sop_version_id if payload is not None else None
    job_type = "index_version" if target_id is not None else "full_rebuild"
    job = ingest_published_sops(
        db,
        settings=settings,
        actor=current_user,
        target_version_id=target_id,
        job_type=job_type,
    )
    if job.status == "failed":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=job.error_message or "RAG indexing failed.",
        )
    return SOPIndexJobResponse.model_validate(job)


@router.post("/rebuild", response_model=SOPIndexJobResponse)
def rebuild_rag_index(
    current_user: User = Depends(require_permissions(Permission.RAG_MANAGE)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SOPIndexJobResponse:
    """Rebuild the entire FAISS index from published PostgreSQL SOP records (Administrator only)."""
    job = ingest_published_sops(
        db,
        settings=settings,
        actor=current_user,
        job_type="full_rebuild",
    )
    if job.status == "failed":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=job.error_message or "RAG index rebuild failed.",
        )
    return SOPIndexJobResponse.model_validate(job)


@router.get("/jobs", response_model=list[SOPIndexJobResponse])
def get_rag_index_jobs(
    limit: int = 50,
    _: User = Depends(require_permissions(Permission.RAG_MANAGE)),
    db: Session = Depends(get_db),
) -> list[SOPIndexJobResponse]:
    """List RAG indexing jobs newest-first (Administrator only)."""
    return [SOPIndexJobResponse.model_validate(j) for j in list_index_jobs(db, limit=limit)]


@router.get("/errors")
def get_rag_errors(
    _: User = Depends(require_permissions(Permission.RAG_MANAGE)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List failed indexing jobs and SOP versions with failed RAG sync (Administrator only)."""
    failed_jobs = [
        SOPIndexJobResponse.model_validate(j).model_dump(mode="json")
        for j in list_index_jobs(db, status_filter="failed")
    ]
    failed_versions = db.execute(
        select(SOPVersion.id, SOP.sop_code, SOPVersion.version_number, SOPVersion.rag_index_status)
        .join(SOP, SOPVersion.sop_id == SOP.id)
        .where(SOPVersion.rag_index_status == "failed")
    ).all()
    return {
        "failed_jobs": failed_jobs,
        "failed_versions": [
            {
                "sop_version_id": str(vid),
                "sop_code": code,
                "version_number": ver,
                "rag_index_status": status_val,
            }
            for vid, code, ver, status_val in failed_versions
        ],
    }


@router.get("/verify", response_model=RAGIntegrityReport)
def verify_rag_integrity(
    _: User = Depends(require_permissions(Permission.RAG_MANAGE)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RAGIntegrityReport:
    """Verify active FAISS index SHA-256 and DB published chunk parity (Administrator only)."""
    store = FAISSVectorStore(build_storage_backend(settings))
    return store.verify_integrity(db)
