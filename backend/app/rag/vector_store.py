"""FAISS IndexFlatIP persistence, loading, and integrity verification."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Optional

import faiss
import numpy as np
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.rag import SOPChunk
from app.db.models.sop import SOP, SOPVersion
from app.rag.storage import IndexStorageBackend
from app.schemas.common import BaseSchema
from app.schemas.rag import RAGIntegrityReport
from app.schemas.workflow import SOPStatus

ACTIVE_POINTER_KEY = "active.json"


class IndexManifest(BaseSchema):
    """Metadata manifest persisted alongside every FAISS binary index."""

    index_version: str
    embedding_model: str
    embedding_dimension: int
    similarity_metric: str = "cosine_ip"
    chunk_count: int
    vector_sha256: str
    published_sop_version_ids: list[str] = Field(default_factory=list)
    chunk_ids: list[str] = Field(default_factory=list)
    created_at: datetime


class FAISSVectorStore:
    """Manages versioned FAISS cosine-similarity indexes via IndexStorageBackend."""

    def __init__(self, storage: IndexStorageBackend) -> None:
        self.storage = storage
        self._cached_version: Optional[str] = None
        self._cached_index: Optional[faiss.Index] = None
        self._cached_manifest: Optional[IndexManifest] = None

    @staticmethod
    def _index_key(index_version: str) -> str:
        return f"{index_version}/index.faiss"

    @staticmethod
    def _manifest_key(index_version: str) -> str:
        return f"{index_version}/manifest.json"

    def build_and_persist(
        self,
        vectors: np.ndarray,
        chunk_ids: list[str],
        *,
        index_version: str,
        embedding_model: str,
        embedding_dimension: int,
        published_sop_version_ids: list[str],
    ) -> IndexManifest:
        """Build an IndexFlatIP, persist index + manifest, and atomically activate it."""
        if len(chunk_ids) != vectors.shape[0]:
            raise ValueError("Vector count does not match chunk_ids length.")

        index = faiss.IndexFlatIP(embedding_dimension)
        if len(chunk_ids) > 0:
            arr = np.ascontiguousarray(vectors, dtype=np.float32)
            faiss.normalize_L2(arr)
            index.add(arr)

        serialized = bytes(faiss.serialize_index(index))
        vector_sha256 = hashlib.sha256(serialized).hexdigest()
        manifest = IndexManifest(
            index_version=index_version,
            embedding_model=embedding_model,
            embedding_dimension=embedding_dimension,
            similarity_metric="cosine_ip",
            chunk_count=len(chunk_ids),
            vector_sha256=vector_sha256,
            published_sop_version_ids=published_sop_version_ids,
            chunk_ids=chunk_ids,
            created_at=datetime.now(timezone.utc),
        )

        self.storage.write_bytes(self._index_key(index_version), serialized)
        self.storage.write_bytes(
            self._manifest_key(index_version),
            manifest.model_dump_json(indent=2).encode("utf-8"),
        )
        pointer_payload = json.dumps({"active_index_version": index_version}).encode("utf-8")
        self.storage.write_bytes(ACTIVE_POINTER_KEY, pointer_payload)

        self._cached_version = index_version
        self._cached_index = index
        self._cached_manifest = manifest
        return manifest

    def get_active_version(self) -> Optional[str]:
        """Return currently active index_version from storage pointer, or None."""
        if not self.storage.exists(ACTIVE_POINTER_KEY):
            return None
        try:
            raw = json.loads(self.storage.read_bytes(ACTIVE_POINTER_KEY).decode("utf-8"))
            val = raw.get("active_index_version")
            return str(val) if val else None
        except (ValueError, OSError):
            return None

    def load_active(self) -> Optional[tuple[faiss.Index, IndexManifest]]:
        """Load active FAISS index and manifest, reusing cache when unchanged."""
        active_version = self.get_active_version()
        if not active_version:
            return None

        if (
            self._cached_version == active_version
            and self._cached_index is not None
            and self._cached_manifest is not None
        ):
            return self._cached_index, self._cached_manifest

        manifest_raw = self.storage.read_bytes(self._manifest_key(active_version))
        manifest = IndexManifest.model_validate_json(manifest_raw.decode("utf-8"))
        index_bytes = self.storage.read_bytes(self._index_key(active_version))
        if hashlib.sha256(index_bytes).hexdigest() != manifest.vector_sha256:
            raise ValueError(
                f"FAISS index checksum mismatch for version '{active_version}'."
            )
        index = faiss.deserialize_index(np.frombuffer(index_bytes, dtype=np.uint8))

        self._cached_version = active_version
        self._cached_index = index
        self._cached_manifest = manifest
        return index, manifest

    def search(
        self,
        query_vector: np.ndarray,
        *,
        top_k: int = 5,
    ) -> tuple[list[tuple[str, float]], Optional[IndexManifest]]:
        """Search the active FAISS index and return (chunk_id, cosine_score) pairs."""
        loaded = self.load_active()
        if loaded is None:
            return [], None
        index, manifest = loaded
        if index.ntotal == 0 or not manifest.chunk_ids:
            return [], manifest

        vec = np.ascontiguousarray(query_vector.reshape(1, -1), dtype=np.float32)
        faiss.normalize_L2(vec)
        k = min(max(1, top_k), index.ntotal)
        scores, indices = index.search(vec, k)

        matches: list[tuple[str, float]] = []
        for idx_val, score_val in zip(indices[0], scores[0]):
            pos = int(idx_val)
            if 0 <= pos < len(manifest.chunk_ids):
                matches.append((manifest.chunk_ids[pos], float(score_val)))
        return matches, manifest

    def verify_integrity(self, db: Session) -> RAGIntegrityReport:
        """Verify active FAISS index, manifest SHA-256, and DB published chunk parity."""
        issues: list[str] = []
        active_version = self.get_active_version()
        if not active_version:
            return RAGIntegrityReport(
                healthy=False,
                issues=["No active RAG index has been built yet."],
            )

        try:
            loaded = self.load_active()
        except Exception as exc:
            return RAGIntegrityReport(
                healthy=False,
                active_index_version=active_version,
                issues=[f"Failed to load active index '{active_version}': {exc}"],
            )

        if loaded is None:
            return RAGIntegrityReport(
                healthy=False,
                active_index_version=active_version,
                issues=["Active index pointer exists but manifest/index could not be loaded."],
            )

        index, manifest = loaded
        if index.ntotal != manifest.chunk_count or len(manifest.chunk_ids) != manifest.chunk_count:
            issues.append(
                f"Vector count mismatch: faiss={index.ntotal}, manifest={manifest.chunk_count}."
            )

        active_db_chunks = list(
            db.scalars(
                select(SOPChunk).where(
                    SOPChunk.is_active.is_(True),
                    SOPChunk.index_version == active_version,
                )
            ).all()
        )
        db_ids = {c.chunk_id for c in active_db_chunks}
        manifest_ids = set(manifest.chunk_ids)
        if db_ids != manifest_ids:
            issues.append(
                f"DB active chunk set ({len(db_ids)}) differs from manifest ({len(manifest_ids)})."
            )

        # Ensure every active chunk belongs strictly to an active published SOP version.
        if active_db_chunks:
            ver_ids = {c.sop_version_id for c in active_db_chunks}
            rows = db.execute(
                select(SOPVersion.id, SOPVersion.status, SOP.is_archived)
                .join(SOP, SOPVersion.sop_id == SOP.id)
                .where(SOPVersion.id.in_(ver_ids))
            ).all()
            for vid, vstatus, is_arch in rows:
                if vstatus != SOPStatus.PUBLISHED.value or is_arch:
                    issues.append(
                        f"Active chunk references non-published/archived version {vid}."
                    )

        return RAGIntegrityReport(
            healthy=len(issues) == 0,
            active_index_version=active_version,
            faiss_vector_count=int(index.ntotal),
            manifest_chunk_count=manifest.chunk_count,
            db_active_chunk_count=len(active_db_chunks),
            issues=issues,
        )
