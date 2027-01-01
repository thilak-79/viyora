"""Reciprocal Rank Fusion (RRF) for combining lexical and semantic rankings."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_RRF_K = 60


@dataclass(frozen=True)
class RetrievedChunk:
    """A retrieved chunk with full source/citation metadata and fusion scores."""

    chunk_id: str
    source_id: str
    page: int | None
    section: str | None
    chunk_index: int
    text: str
    source_url: str
    publisher: str
    retrieved_at: str
    source_type: str
    validation_state: str
    keyword_rank: int | None = None
    semantic_rank: int | None = None
    rrf_score: float = 0.0


def reciprocal_rank_fusion(
    keyword_results: list[RetrievedChunk],
    semantic_results: list[RetrievedChunk],
    *,
    k: int = DEFAULT_RRF_K,
    top_n: int = 10,
) -> list[RetrievedChunk]:
    """Fuse keyword and semantic lists using RRF: sum(1 / (k + rank)).

    Deduplicates by `chunk_id` and breaks ties deterministically by `chunk_id`.
    """
    if k < 1:
        raise ValueError("RRF constant k must be >= 1")
    if top_n < 0:
        raise ValueError("top_n must be >= 0")
    if top_n == 0:
        return []

    scores: dict[str, float] = {}
    kw_ranks: dict[str, int] = {}
    sem_ranks: dict[str, int] = {}
    by_id: dict[str, RetrievedChunk] = {}

    for rank, item in enumerate(keyword_results, start=1):
        if item.chunk_id not in kw_ranks:
            kw_ranks[item.chunk_id] = rank
            scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + 1.0 / (k + rank)
            by_id.setdefault(item.chunk_id, item)

    for rank, item in enumerate(semantic_results, start=1):
        if item.chunk_id not in sem_ranks:
            sem_ranks[item.chunk_id] = rank
            scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + 1.0 / (k + rank)
            by_id.setdefault(item.chunk_id, item)

    fused: list[RetrievedChunk] = []
    for cid, base in by_id.items():
        fused.append(
            RetrievedChunk(
                chunk_id=base.chunk_id,
                source_id=base.source_id,
                page=base.page,
                section=base.section,
                chunk_index=base.chunk_index,
                text=base.text,
                source_url=base.source_url,
                publisher=base.publisher,
                retrieved_at=base.retrieved_at,
                source_type=base.source_type,
                validation_state=base.validation_state,
                keyword_rank=kw_ranks.get(cid),
                semantic_rank=sem_ranks.get(cid),
                rrf_score=scores[cid],
            )
        )

    fused.sort(key=lambda item: (-item.rrf_score, item.chunk_id))
    return fused[:top_n]
