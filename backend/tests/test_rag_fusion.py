"""Tests for Reciprocal Rank Fusion (RRF), deduplication, and deterministic ranking."""

import math

import pytest

from app.rag.fusion import RetrievedChunk, reciprocal_rank_fusion


def _chunk(cid: str, source_id: str = "ln_001") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        source_id=source_id,
        page=1,
        section="Eligibility",
        chunk_index=0,
        text=f"Evidence text for {cid}",
        source_url="https://www.peoplesbank.lk/example.pdf",
        publisher="People's Bank",
        retrieved_at="2026-12-26",
        source_type="pdf",
        validation_state="verified",
    )


def test_rrf_score_calculation_and_deduplication():
    c1, c2, c3 = _chunk("c1"), _chunk("c2"), _chunk("c3")
    kw = [c1, c2]  # c1 rank 1, c2 rank 2
    sem = [c2, c3]  # c2 rank 1, c3 rank 2

    fused = reciprocal_rank_fusion(kw, sem, k=60, top_n=10)
    assert [c.chunk_id for c in fused] == ["c2", "c1", "c3"]

    by_id = {c.chunk_id: c for c in fused}
    # c2 appears in both (rank 2 kw + rank 1 sem): 1/62 + 1/61
    assert math.isclose(by_id["c2"].rrf_score, (1 / 62) + (1 / 61), rel_tol=1e-9)
    assert by_id["c2"].keyword_rank == 2
    assert by_id["c2"].semantic_rank == 1
    assert by_id["c1"].keyword_rank == 1
    assert by_id["c1"].semantic_rank is None


def test_deterministic_tie_breaking_and_top_k():
    a, b, c = _chunk("c_b"), _chunk("c_a"), _chunk("c_c")
    # c_b at rank 1 kw only (1/61), c_a at rank 1 sem only (1/61) -> exact tie
    fused = reciprocal_rank_fusion([a, c], [b], k=60, top_n=2)
    assert len(fused) == 2
    assert [x.chunk_id for x in fused] == ["c_a", "c_b"]


def test_empty_inputs():
    assert reciprocal_rank_fusion([], [], k=60, top_n=10) == []
    assert reciprocal_rank_fusion([_chunk("c1")], [], k=60, top_n=0) == []
