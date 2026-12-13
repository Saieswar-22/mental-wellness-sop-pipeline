"""Storage abstraction for persisted FAISS indexes and manifests."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol


class IndexStorageBackend(Protocol):
    """Backend-agnostic storage contract (local filesystem or durable object storage)."""

    def write_bytes(self, key: str, data: bytes) -> None: ...

    def read_bytes(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...

    def delete(self, key: str) -> None: ...


class LocalFilesystemIndexStorage:
    """Atomic local filesystem implementation of IndexStorageBackend."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        clean = key.lstrip("/").replace("\\", "/")
        target = (self.base_dir / clean).resolve()
        root = self.base_dir.resolve()
        if target != root and root not in target.parents:
            raise ValueError(f"Unsafe storage key '{key}'.")
        return target

    def write_bytes(self, key: str, data: bytes) -> None:
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target.with_suffix(target.suffix + ".tmp")
        tmp_path.write_bytes(data)
        os.replace(tmp_path, target)

    def read_bytes(self, key: str) -> bytes:
        target = self._resolve(key)
        if not target.exists():
            raise FileNotFoundError(f"Index artifact '{key}' does not exist.")
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        return self._resolve(key).exists()

    def delete(self, key: str) -> None:
        target = self._resolve(key)
        if target.exists():
            target.unlink()
