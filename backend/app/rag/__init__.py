"""Retrieval-Augmented Generation (RAG) pipeline over published SOPs."""

from app.rag.chunking import (
    SOPChunkPayload,
    chunk_published_sop_version,
    extract_pdf_pages,
    split_section_text,
)
from app.rag.embeddings import (
    DeterministicHashEmbeddingProvider,
    EmbeddingModelUnavailableError,
    EmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
)
from app.rag.ingestion import (
    build_embedding_provider,
    build_storage_backend,
    get_rag_status,
    ingest_published_sops,
    list_index_jobs,
)
from app.rag.retrieval import FAISSSOPRetriever
from app.rag.storage import IndexStorageBackend, LocalFilesystemIndexStorage
from app.rag.vector_store import FAISSVectorStore, IndexManifest

__all__ = [
    "DeterministicHashEmbeddingProvider",
    "EmbeddingModelUnavailableError",
    "EmbeddingProvider",
    "FAISSSOPRetriever",
    "FAISSVectorStore",
    "IndexManifest",
    "IndexStorageBackend",
    "LocalFilesystemIndexStorage",
    "SOPChunkPayload",
    "SentenceTransformerEmbeddingProvider",
    "build_embedding_provider",
    "build_storage_backend",
    "chunk_published_sop_version",
    "extract_pdf_pages",
    "get_rag_status",
    "ingest_published_sops",
    "list_index_jobs",
    "split_section_text",
]
