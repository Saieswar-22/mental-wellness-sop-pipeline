"""ORM models for RAG indexing jobs, rebuildable SOP chunks, and retrieved chunk traces."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class SOPIndexJob(Base):
    """Tracks FAISS indexing/rebuild operations and error states."""

    __tablename__ = "sop_index_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    sop_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sop_versions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    job_type: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    index_version: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(200), nullable=False)
    embedding_dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    similarity_metric: Mapped[str] = mapped_column(
        String(40), default="cosine_ip", nullable=False
    )
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    triggered_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True, nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class SOPChunk(Base):
    """Section-aware SOP chunk persisted in DB so FAISS indexes are rebuildable."""

    __tablename__ = "sop_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    chunk_id: Mapped[str] = mapped_column(
        String(150), unique=True, index=True, nullable=False
    )
    sop_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sops.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sop_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sop_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sop_code: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    sop_title: Mapped[str] = mapped_column(String(200), nullable=False)
    version_number: Mapped[str] = mapped_column(String(30), nullable=False)
    section_number: Mapped[int] = mapped_column(Integer, nullable=False)
    section_title: Mapped[str] = mapped_column(String(200), nullable=False)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_location: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, index=True, nullable=False
    )
    faiss_position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    index_version: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class RetrievedChunk(Base):
    """Historical retrieval trace preserving exact SOP version and chunk citations."""

    __tablename__ = "retrieved_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    trace_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    sop_chunk_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sop_chunks.id", ondelete="SET NULL"),
        nullable=True,
    )
    sop_code: Mapped[str] = mapped_column(String(30), nullable=False)
    sop_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    version_number: Mapped[str] = mapped_column(String(30), nullable=False)
    section_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    section_title: Mapped[str] = mapped_column(String(200), nullable=False)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    chunk_id: Mapped[str] = mapped_column(String(150), nullable=False)
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    index_version: Mapped[str] = mapped_column(String(80), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True, nullable=False
    )
