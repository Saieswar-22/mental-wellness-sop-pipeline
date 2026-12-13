"""Sentence Transformers embedding provider with in-process model caching."""

from __future__ import annotations

import hashlib
import threading
from typing import Any, Protocol

import numpy as np


class EmbeddingModelUnavailableError(RuntimeError):
    """Raised when the configured embedding model cannot be loaded."""


class EmbeddingProvider(Protocol):
    """Contract for generating L2-normalized float32 embeddings."""

    model_name: str
    dimension: int

    def embed_texts(self, texts: list[str]) -> np.ndarray: ...


_MODEL_CACHE_LOCK = threading.Lock()
_MODEL_CACHE: dict[str, Any] = {}


def _load_sentence_transformer(model_name: str) -> Any:
    """Load and cache a SentenceTransformer instance once per model_name."""
    with _MODEL_CACHE_LOCK:
        cached = _MODEL_CACHE.get(model_name)
        if cached is not None:
            return cached
        try:
            from sentence_transformers import SentenceTransformer

            try:
                model = SentenceTransformer(model_name, local_files_only=True)
            except Exception:
                model = SentenceTransformer(model_name)
        except Exception as exc:
            raise EmbeddingModelUnavailableError(
                f"Failed to load SentenceTransformer model '{model_name}': {exc}"
            ) from exc
        _MODEL_CACHE[model_name] = model
        return model


def _get_model_dimension(model: Any) -> int | None:
    if hasattr(model, "get_embedding_dimension"):
        return model.get_embedding_dimension()
    if hasattr(model, "get_sentence_embedding_dimension"):
        return model.get_sentence_embedding_dimension()
    return None


class SentenceTransformerEmbeddingProvider:
    """Sentence Transformers embedding provider using in-process model caching."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        *,
        default_dimension: int = 384,
    ) -> None:
        self.model_name = model_name
        self._default_dimension = default_dimension
        self._resolved_dimension: int | None = None

    @property
    def dimension(self) -> int:
        if self._resolved_dimension is not None:
            return self._resolved_dimension
        cached = _MODEL_CACHE.get(self.model_name)
        if cached is not None:
            dim = _get_model_dimension(cached)
            if isinstance(dim, int) and dim > 0:
                self._resolved_dimension = dim
                return dim
        return self._default_dimension

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Encode texts into L2-normalized float32 vectors."""
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)

        model = _load_sentence_transformer(self.model_name)
        dim = _get_model_dimension(model)
        if isinstance(dim, int) and dim > 0:
            self._resolved_dimension = dim

        vectors = model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)


class DeterministicHashEmbeddingProvider:
    """Zero-download deterministic n-gram projection embedder for fast isolated tests."""

    def __init__(self, dimension: int = 384) -> None:
        self.model_name = "deterministic-hash-test-v1"
        self.dimension = dimension

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        matrix = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for row_idx, text in enumerate(texts):
            tokens = [tok.strip(".,:;!?()[]{}\"'").lower() for tok in text.split()]
            for tok in tokens:
                if len(tok) < 2:
                    continue
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                bucket = int.from_bytes(digest[:4], "big") % self.dimension
                sign = 1.0 if (digest[4] % 2 == 0) else -1.0
                matrix[row_idx, bucket] += sign
            norm = float(np.linalg.norm(matrix[row_idx]))
            if norm > 0.0:
                matrix[row_idx] /= norm
        return matrix
