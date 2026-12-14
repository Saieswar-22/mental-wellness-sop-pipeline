"""FAISS-backed retrieval implementing the Phase 3 SOPRetriever protocol."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.db.models.rag import RetrievedChunk, SOPChunk
from app.db.models.sop import SOP, SOPVersion
from app.rag.embeddings import EmbeddingProvider
from app.rag.ingestion import build_embedding_provider, build_storage_backend
from app.rag.storage import IndexStorageBackend
from app.rag.vector_store import FAISSVectorStore
from app.schemas.agents import RetrievedPassage
from app.schemas.common import SourceReference
from app.schemas.workflow import SOPStatus

logger = get_logger(__name__)


class FAISSSOPRetriever:
    """Retrieves published-only SOP passages from FAISS + PostgreSQL metadata."""

    def __init__(
        self,
        db: Session,
        *,
        settings: Optional[Settings] = None,
        embedding_provider: Optional[EmbeddingProvider] = None,
        storage: Optional[IndexStorageBackend] = None,
        similarity_threshold: Optional[float] = None,
        trace_id: Optional[str] = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.embedder = embedding_provider or build_embedding_provider(self.settings)
        self.store = FAISSVectorStore(storage or build_storage_backend(self.settings))
        self.similarity_threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else self.settings.rag_similarity_threshold
        )
        self.trace_id = trace_id

    def retrieve(
        self,
        query: str,
        *,
        incident_category: str,
        supplied_passages: Optional[list[RetrievedPassage]] = None,
        limit: int = 5,
    ) -> tuple[list[RetrievedPassage], Optional[str]]:
        """Search FAISS for active published SOP passages meeting similarity_threshold."""
        _ = supplied_passages  # Retrieval always uses authoritative indexed published SOPs.
        try:
            loaded = self.store.load_active()
        except Exception as exc:
            logger.warning(
                "Active RAG index could not be loaded",
                extra={"extra_data": {"error": type(exc).__name__}},
            )
            return [], "rag-index-unavailable"

        if loaded is None:
            return [], "rag-index-unavailable"

        _, manifest = loaded
        combined_query = f"{incident_category}: {query}".strip()
        try:
            query_vecs = self.embedder.embed_texts([combined_query])
        except Exception as exc:
            logger.warning(
                "Query embedding generation failed",
                extra={"extra_data": {"error": type(exc).__name__}},
            )
            return [], f"{manifest.index_version}:embed-error"

        if query_vecs.shape[0] == 0:
            return [], manifest.index_version

        # Over-fetch so metadata/threshold filtering + procedural section weighting yields top `limit`.
        candidate_k = max(limit * 4, 24)
        raw_matches, _ = self.store.search(query_vecs[0], top_k=candidate_k)
        if not raw_matches:
            return [], manifest.index_version

        above_threshold = [
            (cid, score)
            for cid, score in raw_matches
            if score >= self.similarity_threshold
        ]
        if not above_threshold:
            return [], manifest.index_version

        score_by_chunk_id = {cid: score for cid, score in above_threshold}
        stmt = (
            select(SOPChunk, SOPVersion, SOP)
            .join(SOPVersion, SOPChunk.sop_version_id == SOPVersion.id)
            .join(SOP, SOPChunk.sop_id == SOP.id)
            .where(
                SOPChunk.chunk_id.in_(list(score_by_chunk_id.keys())),
                SOPChunk.is_active.is_(True),
                SOPChunk.index_version == manifest.index_version,
                SOPVersion.status == SOPStatus.PUBLISHED.value,
                SOP.is_archived.is_(False),
            )
        )
        rows = self.db.execute(stmt).all()
        row_by_chunk_id = {chunk.chunk_id: (chunk, ver, sop) for chunk, ver, sop in rows}

        # Boost actionable procedural & escalation sections (7 & 8) above administrative boilerplate
        # sections without mutating the reported similarity score or bypassing similarity_threshold.
        section_boost_map = {
            "7": 0.12,
            "8": 0.12,
            "5": 0.05,
            "10": 0.05,
            "1": -0.05,
            "13": -0.05,
            "14": -0.05,
        }
        ranked: list[tuple[float, float, SOPChunk, SOPVersion, SOP]] = []
        for chunk_id, score in above_threshold:
            matched = row_by_chunk_id.get(chunk_id)
            if matched is None:
                continue
            chunk, ver, sop = matched
            clamped_score = round(max(0.0, min(1.0, float(score))), 4)
            boost = section_boost_map.get(str(chunk.section_number).strip(), 0.0)
            ranked.append((clamped_score + boost, clamped_score, chunk, ver, sop))

        ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)

        passages: list[RetrievedPassage] = []
        for _, clamped_score, chunk, ver, sop in ranked[:limit]:
            ref = SourceReference(
                sop_id=sop.sop_code,
                sop_title=sop.title,
                sop_version_id=ver.id,
                version_number=ver.version_number,
                section_number=str(chunk.section_number),
                section_title=chunk.section_title,
                page_number=chunk.page_number,
                chunk_id=chunk.chunk_id,
                excerpt=chunk.content[:240],
                relevance_score=clamped_score,
                indexed_at=chunk.created_at,
            )
            passages.append(
                RetrievedPassage(
                    reference=ref,
                    content=chunk.content,
                    match_reason=(
                        f"FAISS {manifest.similarity_metric} score={clamped_score:.4f} "
                        f"(threshold={self.similarity_threshold:.2f})"
                    ),
                )
            )
            if self.trace_id:
                self.db.add(
                    RetrievedChunk(
                        trace_id=self.trace_id,
                        sop_chunk_id=chunk.id,
                        sop_code=sop.sop_code,
                        sop_version_id=ver.id,
                        version_number=ver.version_number,
                        section_number=chunk.section_number,
                        section_title=chunk.section_title,
                        page_number=chunk.page_number,
                        chunk_id=chunk.chunk_id,
                        similarity_score=clamped_score,
                        index_version=manifest.index_version,
                    )
                )
            if len(passages) >= limit:
                break

        if self.trace_id and passages:
            self.db.commit()

        return passages, manifest.index_version
