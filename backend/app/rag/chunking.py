"""Section-aware SOP chunking and PyMuPDF text extraction."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from uuid import UUID

import pymupdf

from app.schemas.sop import SOPVersionDetail


@dataclass(frozen=True)
class SOPChunkPayload:
    """Self-contained chunk payload preserving full SOP and section provenance."""

    chunk_id: str
    sop_id: UUID
    sop_code: str
    sop_title: str
    sop_version_id: UUID
    version_number: str
    section_number: int
    section_title: str
    page_number: Optional[int]
    source_location: str
    published_at: Optional[datetime]
    content: str
    content_sha256: str


def normalize_text(text: str) -> str:
    """Normalize whitespace while preserving paragraph structure."""
    lines = [re.sub(r"[ \t]+", " ", line.strip()) for line in text.splitlines()]
    collapsed = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", collapsed).strip()


def split_section_text(
    text: str,
    *,
    max_chars: int = 800,
    overlap_chars: int = 120,
) -> list[str]:
    """Split a single section's normalized text into bounded overlapping chunks."""
    cleaned = normalize_text(text)
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    step = max(1, max_chars - min(overlap_chars, max_chars // 2))
    chunks: list[str] = []
    start = 0
    length = len(cleaned)

    while start < length:
        end = min(length, start + max_chars)
        if end < length:
            # Prefer breaking cleanly on paragraph, sentence, or whitespace boundaries.
            window = cleaned[start:end]
            for sep in ("\n\n", "\n", ". ", " "):
                pos = window.rfind(sep)
                if pos > max_chars // 3:
                    end = start + pos + len(sep)
                    break
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        start = max(start + 1, end - overlap_chars)
        if start >= end:
            start = end
        elif end - start < step and len(chunks) > 100:
            break
    return chunks


def chunk_published_sop_version(
    version: SOPVersionDetail,
    *,
    max_chars: int = 800,
    overlap_chars: int = 120,
    page_map: Optional[dict[int, int]] = None,
) -> list[SOPChunkPayload]:
    """Chunk an active published SOPVersionDetail without crossing section boundaries."""
    chunks: list[SOPChunkPayload] = []
    for sec in sorted(version.sections, key=lambda item: item.section_number):
        pieces = split_section_text(
            sec.content, max_chars=max_chars, overlap_chars=overlap_chars
        )
        page_num = page_map.get(sec.section_number) if page_map else None
        for idx, piece in enumerate(pieces):
            chunk_id = (
                f"{version.sop_code.lower()}-v{version.version_number}-"
                f"sec{sec.section_number}-c{idx}"
            )
            source_location = (
                f"Section {sec.section_number} ({sec.title}), Page {page_num}"
                if page_num is not None
                else f"Section {sec.section_number} ({sec.title})"
            )
            digest = hashlib.sha256(piece.encode("utf-8")).hexdigest()
            chunks.append(
                SOPChunkPayload(
                    chunk_id=chunk_id,
                    sop_id=version.sop_id,
                    sop_code=version.sop_code,
                    sop_title=version.title,
                    sop_version_id=version.id,
                    version_number=version.version_number,
                    section_number=sec.section_number,
                    section_title=sec.title,
                    page_number=page_num,
                    source_location=source_location,
                    published_at=version.published_at,
                    content=piece,
                    content_sha256=digest,
                )
            )
    return chunks


def extract_pdf_pages(pdf_bytes: bytes) -> list[tuple[int, str]]:
    """Extract text and 1-based page numbers from a text-based PDF (no OCR)."""
    pages: list[tuple[int, str]] = []
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        for idx in range(len(doc)):
            text = normalize_text(doc[idx].get_text("text"))
            if text:
                pages.append((idx + 1, text))
    return pages
