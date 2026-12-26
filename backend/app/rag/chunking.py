"""Page-aware and section-aware document chunking for Module 3.

Preserves exact source_id, page number, section heading, deterministic chunk_id,
and source metadata so every retrieved chunk remains traceable for citations.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from app.rag.pdf_parser import ParsedDocument

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 150


@dataclass(frozen=True)
class DocumentChunk:
    """A single traceable text chunk ready for indexing and retrieval."""

    chunk_id: str
    source_id: str
    page: int | None
    section: str | None
    chunk_index: int
    text: str
    source_url: str | None = None
    publisher: str | None = None
    retrieved_at: str | None = None


def make_chunk_id(source_id: str, chunk_index: int, page: int | None, text: str) -> str:
    """Generate a deterministic, collision-resistant chunk identifier."""
    digest = hashlib.sha256(f"{source_id}:{page}:{chunk_index}:{text}".encode("utf-8")).hexdigest()[:10]
    return f"{source_id}_c{chunk_index:04d}_{digest}"


def _split_segment(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split a single page/section text into overlapping windows on natural boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    length = len(cleaned)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            # Prefer paragraph, newline, sentence, or space boundary
            split_at = -1
            for sep in ("\n\n", "\n", ". ", "; ", " "):
                pos = cleaned.rfind(sep, start + chunk_size // 2, end)
                if pos != -1:
                    split_at = pos + len(sep.rstrip())
                    break
            if split_at > start:
                end = split_at

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= length:
            break
        next_start = max(end - chunk_overlap, start + 1)
        # Snap overlap start forward to a word boundary if mid-word
        if next_start > 0 and next_start < length and not cleaned[next_start - 1].isspace():
            space_pos = cleaned.find(" ", next_start, end)
            if space_pos != -1:
                next_start = space_pos + 1
        start = next_start

    return chunks


def chunk_document(
    document: ParsedDocument,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    source_url: str | None = None,
    publisher: str | None = None,
    retrieved_at: str | None = None,
) -> list[DocumentChunk]:
    """Chunk a `ParsedDocument` without ever mixing text across different pages."""
    if chunk_size < 100:
        raise ValueError("chunk_size must be at least 100 characters")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size")

    result: list[DocumentChunk] = []
    chunk_index = 0

    for page_obj in document.pages:
        if page_obj.is_scanned or not page_obj.text.strip():
            continue
        segments = _split_segment(page_obj.text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for segment in segments:
            cid = make_chunk_id(document.source_id, chunk_index, page_obj.page, segment)
            result.append(
                DocumentChunk(
                    chunk_id=cid,
                    source_id=document.source_id,
                    page=page_obj.page,
                    section=page_obj.section,
                    chunk_index=chunk_index,
                    text=segment,
                    source_url=source_url,
                    publisher=publisher,
                    retrieved_at=retrieved_at,
                )
            )
            chunk_index += 1

    return result


def chunks_to_db_dicts(
    chunks: list[DocumentChunk],
    embedding_model: str | None = None,
) -> list[dict[str, Any]]:
    """Convert `DocumentChunk` objects into dicts matching `app.db.models.chunks`."""
    return [
        {
            "chunk_id": chunk.chunk_id,
            "source_id": chunk.source_id,
            "page": chunk.page,
            "section": chunk.section,
            "chunk_index": chunk.chunk_index,
            "text": chunk.text,
            "embedding_model": embedding_model,
        }
        for chunk in chunks
    ]
