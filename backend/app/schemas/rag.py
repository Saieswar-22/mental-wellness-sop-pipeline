"""Pydantic schemas for RAG indexing, integrity verification, and retrieval APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema


class SOPIndexJobResponse(BaseSchema):
    """Persisted RAG indexing or rebuild job status."""

    id: UUID
    sop_version_id: Optional[UUID] = None
    job_type: str
    status: str
    index_version: str
    embedding_model: str
    embedding_dimension: int
    similarity_metric: str
    chunk_count: int
    triggered_by_id: Optional[UUID] = None
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class RAGIndexStatusResponse(BaseSchema):
    """Summary of active FAISS index availability and configuration."""

    index_available: bool
    active_index_version: Optional[str] = None
    active_chunk_count: int = 0
    published_version_count: int = 0
    embedding_model: str
    embedding_dimension: int
    similarity_metric: str = "cosine_ip"
    similarity_threshold: float
    storage_backend: str
    last_job: Optional[SOPIndexJobResponse] = None


class RAGIntegrityReport(BaseSchema):
    """Result of verifying active FAISS index against manifest and PostgreSQL."""

    healthy: bool
    active_index_version: Optional[str] = None
    faiss_vector_count: int = 0
    manifest_chunk_count: int = 0
    db_active_chunk_count: int = 0
    issues: list[str] = Field(default_factory=list)


class RAGIndexTriggerRequest(BaseSchema):
    """Optional target version filter for administrator indexing trigger."""

    sop_version_id: Optional[UUID] = None
