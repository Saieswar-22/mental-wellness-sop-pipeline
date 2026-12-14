"""Published-only SOP ingestion and FAISS index rebuild service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.permissions import RoleName
from app.db.models.rag import SOPChunk, SOPIndexJob
from app.db.models.sop import SOP, SOPVersion
from app.db.models.user import User
from app.rag.chunking import SOPChunkPayload, chunk_published_sop_version
from app.rag.embeddings import EmbeddingProvider, SentenceTransformerEmbeddingProvider
from app.rag.storage import IndexStorageBackend, LocalFilesystemIndexStorage
from app.rag.vector_store import ACTIVE_POINTER_KEY, FAISSVectorStore
from app.schemas.rag import RAGIndexStatusResponse, SOPIndexJobResponse
from app.schemas.workflow import SOPStatus
from app.services.audit_service import record_audit_event
from app.services.sop_service import list_published_sops

logger = get_logger(__name__)


def utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


def build_storage_backend(settings: Settings) -> IndexStorageBackend:
    """Instantiate the configured index storage backend."""
    return LocalFilesystemIndexStorage(settings.faiss_index_path)


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    """Instantiate the configured Sentence Transformers embedding provider."""
    return SentenceTransformerEmbeddingProvider(
        model_name=settings.embedding_model,
        default_dimension=settings.rag_embedding_dimension,
    )


def ingest_published_sops(
    db: Session,
    *,
    settings: Optional[Settings] = None,
    embedding_provider: Optional[EmbeddingProvider] = None,
    storage: Optional[IndexStorageBackend] = None,
    actor: Optional[User] = None,
    target_version_id: Optional[UUID] = None,
    job_type: str = "full_rebuild",
) -> SOPIndexJob:
    """Extract, chunk, embed, and index ONLY active published SOP versions.

    Draft, review, approved-but-unpublished, archived, and superseded versions
    are strictly excluded. Failed indexing records an explicit failed job and
    marks affected versions as `failed` without silently marking them ready.
    """
    cfg = settings or get_settings()
    embedder = embedding_provider or build_embedding_provider(cfg)
    storage_backend = storage or build_storage_backend(cfg)
    store = FAISSVectorStore(storage_backend)
    previous_pointer_bytes: Optional[bytes] = (
        storage_backend.read_bytes(ACTIVE_POINTER_KEY)
        if storage_backend.exists(ACTIVE_POINTER_KEY)
        else None
    )
    index_version = (
        f"rag-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8]}"
    )

    job = SOPIndexJob(
        sop_version_id=target_version_id,
        job_type=job_type,
        status="running",
        index_version=index_version,
        embedding_model=embedder.model_name,
        embedding_dimension=embedder.dimension,
        similarity_metric="cosine_ip",
        chunk_count=0,
        triggered_by_id=actor.id if actor else None,
        started_at=utcnow(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    published_versions = list_published_sops(db)
    if target_version_id is not None:
        matching = [v for v in published_versions if v.id == target_version_id]
        if not matching:
            return _fail_job(
                db,
                job,
                target_version_id=target_version_id,
                actor=actor,
                error_message=(
                    f"SOP version '{target_version_id}' is not an active published version "
                    "and cannot be indexed."
                ),
            )

    try:
        chunk_payloads: list[SOPChunkPayload] = []
        for ver in published_versions:
            chunk_payloads.extend(
                chunk_published_sop_version(
                    ver,
                    max_chars=cfg.rag_chunk_size_chars,
                    overlap_chars=cfg.rag_chunk_overlap_chars,
                )
            )

        texts = [
            f"{c.sop_code} {c.sop_title} - {c.section_title}\n{c.content}"
            for c in chunk_payloads
        ]
        vectors = embedder.embed_texts(texts)
        resolved_dim = int(vectors.shape[1]) if vectors.shape[0] > 0 else embedder.dimension
        job.embedding_dimension = resolved_dim

        # Build unique DB chunk IDs scoped by index_version? Actually chunk_id in
        # SOPChunk is unique per (sop, version, section, chunk_idx) OR scoped by
        # index_version if rebuilding the same version!
        # Let's delete/deactivate old SOPChunk rows for inactive rebuilds cleanly or
        # include short index_version suffix on DB chunk_id while keeping citation clean.
        # Actually, deactivating prior rows and updating existing chunk_id or scoping:
        # Keeping chunk_id deterministic (`mw-001-v1.0-sec7-c0`) is great for citations;
        # so on rebuild we delete old chunks with matching chunk_id OR deactivate others!
        chunk_ids = [c.chunk_id for c in chunk_payloads]
        store.build_and_persist(
            vectors,
            chunk_ids,
            index_version=index_version,
            embedding_model=embedder.model_name,
            embedding_dimension=resolved_dim,
            published_sop_version_ids=[str(v.id) for v in published_versions],
        )

        # Deactivate all prior active chunks, then upsert current published chunks.
        db.execute(update(SOPChunk).values(is_active=False, faiss_position=None))
        for pos, payload in enumerate(chunk_payloads):
            existing = db.scalar(
                select(SOPChunk).where(SOPChunk.chunk_id == payload.chunk_id)
            )
            if existing is None:
                db.add(
                    SOPChunk(
                        chunk_id=payload.chunk_id,
                        sop_id=payload.sop_id,
                        sop_version_id=payload.sop_version_id,
                        sop_code=payload.sop_code,
                        sop_title=payload.sop_title,
                        version_number=payload.version_number,
                        section_number=payload.section_number,
                        section_title=payload.section_title,
                        page_number=payload.page_number,
                        source_location=payload.source_location,
                        published_at=payload.published_at,
                        is_active=True,
                        faiss_position=pos,
                        index_version=index_version,
                        content=payload.content,
                        content_sha256=payload.content_sha256,
                    )
                )
            else:
                existing.sop_title = payload.sop_title
                existing.is_active = True
                existing.faiss_position = pos
                existing.index_version = index_version
                existing.content = payload.content
                existing.content_sha256 = payload.content_sha256
                existing.published_at = payload.published_at

        # Update SOPVersion rag_index_status truthfully.
        published_ids = {v.id for v in published_versions}
        all_versions = list(db.scalars(select(SOPVersion)).all())
        for ver_row in all_versions:
            if ver_row.id in published_ids:
                ver_row.rag_index_status = "indexed"
            elif ver_row.status == SOPStatus.ARCHIVED.value:
                ver_row.rag_index_status = "excluded_archived"

        job.status = "completed"
        job.chunk_count = len(chunk_payloads)
        job.completed_at = utcnow()
        record_audit_event(
            db,
            actor_id=actor.id if actor else None,
            actor_role=RoleName(actor.role) if actor else None,
            action="rag.index_completed",
            entity_type="sop_index_job",
            entity_id=str(job.id),
            summary=(
                f"Indexed {len(chunk_payloads)} chunk(s) across "
                f"{len(published_versions)} published SOP version(s) into {index_version}."
            ),
            after_state={
                "index_version": index_version,
                "chunk_count": len(chunk_payloads),
                "published_versions": len(published_versions),
            },
            commit=False,
        )
        db.commit()
        db.refresh(job)
        logger.info(
            "RAG indexing completed",
            extra={
                "extra_data": {
                    "index_version": index_version,
                    "chunk_count": len(chunk_payloads),
                    "published_versions": len(published_versions),
                }
            },
        )
        return job

    except Exception as exc:
        db.rollback()
        if previous_pointer_bytes is not None:
            try:
                storage_backend.write_bytes(ACTIVE_POINTER_KEY, previous_pointer_bytes)
            except Exception:
                pass
        return _fail_job(
            db,
            job,
            target_version_id=target_version_id,
            actor=actor,
            error_message=f"{type(exc).__name__}: {exc}",
        )


def _fail_job(
    db: Session,
    job: SOPIndexJob,
    *,
    target_version_id: Optional[UUID],
    actor: Optional[User],
    error_message: str,
) -> SOPIndexJob:
    persisted_job = db.get(SOPIndexJob, job.id) or job
    persisted_job.status = "failed"
    persisted_job.error_message = error_message
    persisted_job.completed_at = utcnow()

    if target_version_id is not None:
        target_ver = db.get(SOPVersion, target_version_id)
        if target_ver is not None:
            target_ver.rag_index_status = "failed"

    record_audit_event(
        db,
        actor_id=actor.id if actor else None,
        actor_role=RoleName(actor.role) if actor else None,
        action="rag.index_failed",
        entity_type="sop_index_job",
        entity_id=str(persisted_job.id),
        summary=f"RAG indexing failed: {error_message[:200]}",
        after_state={"status": "failed"},
        commit=False,
    )
    db.commit()
    db.refresh(persisted_job)
    logger.error(
        "RAG indexing failed",
        extra={
            "extra_data": {
                "job_id": str(persisted_job.id),
                "index_version": persisted_job.index_version,
            }
        },
    )
    return persisted_job


def get_rag_status(
    db: Session,
    *,
    settings: Optional[Settings] = None,
    storage: Optional[IndexStorageBackend] = None,
) -> RAGIndexStatusResponse:
    """Return current FAISS index availability, config, and latest job status."""
    cfg = settings or get_settings()
    store = FAISSVectorStore(storage or build_storage_backend(cfg))
    active_version = store.get_active_version()
    index_available = False
    active_chunk_count = 0

    if active_version:
        try:
            loaded = store.load_active()
            if loaded is not None:
                index_available = True
                active_chunk_count = int(loaded[0].ntotal)
        except Exception:
            index_available = False

    published_count = len(list_published_sops(db))
    last_job = db.scalar(
        select(SOPIndexJob).order_by(SOPIndexJob.started_at.desc()).limit(1)
    )
    return RAGIndexStatusResponse(
        index_available=index_available,
        active_index_version=active_version if index_available else None,
        active_chunk_count=active_chunk_count,
        published_version_count=published_count,
        embedding_model=cfg.embedding_model,
        embedding_dimension=cfg.rag_embedding_dimension,
        similarity_metric="cosine_ip",
        similarity_threshold=cfg.rag_similarity_threshold,
        storage_backend=cfg.storage_backend,
        last_job=(
            SOPIndexJobResponse.model_validate(last_job) if last_job is not None else None
        ),
    )


def list_index_jobs(
    db: Session, *, status_filter: Optional[str] = None, limit: int = 50
) -> list[SOPIndexJob]:
    """List RAG indexing jobs newest-first."""
    stmt = select(SOPIndexJob)
    if status_filter:
        stmt = stmt.where(SOPIndexJob.status == status_filter)
    stmt = stmt.order_by(SOPIndexJob.started_at.desc()).limit(limit)
    return list(db.scalars(stmt).all())
