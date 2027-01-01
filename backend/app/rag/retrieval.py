"""Hybrid RAG retrieval (keyword + semantic + RRF) for Module 3.

Supports PostgreSQL full-text search + pgvector cosine similarity in production,
and a clearly isolated SQLite / in-memory fallback for unit tests.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Literal, Sequence

from sqlalchemy import bindparam, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import chunks as chunks_table, sources as sources_table
from app.rag.fusion import DEFAULT_RRF_K, RetrievedChunk, reciprocal_rank_fusion
from app.schemas.models import DiscoveryPlan

EXCLUDED_SOURCE_STATUSES: tuple[str, ...] = ("superseded", "rejected", "unavailable", "expired")


class RetrievalError(RuntimeError):
    """Raised when database or vector retrieval fails."""


@dataclass(frozen=True)
class RetrievalConfig:
    """Configurable top-K and filtering parameters for hybrid retrieval."""

    keyword_top_k: int = 20
    semantic_top_k: int = 20
    final_top_k: int = 10
    rrf_k: int = DEFAULT_RRF_K
    verified_only: bool = True
    exclude_statuses: tuple[str, ...] = EXCLUDED_SOURCE_STATUSES
    embedding_model: str | None = None


def _tokenize(value: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", value.lower())


def _cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _row_to_retrieved_chunk(row) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=row.chunk_id,
        source_id=row.source_id,
        page=row.page,
        section=row.section,
        chunk_index=row.chunk_index,
        text=row.text,
        source_url=row.canonical_url,
        publisher=row.publisher,
        retrieved_at=row.retrieved_at.isoformat() if hasattr(row.retrieved_at, "isoformat") else str(row.retrieved_at),
        source_type=row.file_type or "",
        validation_state=row.status,
    )


def _fetch_filtered_rows(
    db: Session,
    *,
    source_type: Literal["loan", "tender"] | None,
    verified_only: bool,
    exclude_statuses: tuple[str, ...],
):
    stmt = (
        select(
            chunks_table.c.chunk_id,
            chunks_table.c.source_id,
            chunks_table.c.page,
            chunks_table.c.section,
            chunks_table.c.chunk_index,
            chunks_table.c.text,
            sources_table.c.canonical_url,
            sources_table.c.publisher,
            sources_table.c.retrieved_at,
            sources_table.c.status,
            sources_table.c.file_type,
        )
        .select_from(chunks_table.join(sources_table, chunks_table.c.source_id == sources_table.c.source_id))
    )
    if verified_only:
        stmt = stmt.where(sources_table.c.status == "verified")
    elif exclude_statuses:
        stmt = stmt.where(sources_table.c.status.notin_(exclude_statuses))
    if source_type is not None:
        # source_id prefix convention (ln_ / tn_) or explicit source_type filtering
        prefix = "ln_%" if source_type == "loan" else "tn_%"
        stmt = stmt.where(sources_table.c.source_id.like(prefix))
    return db.execute(stmt).all()


def keyword_search(
    db: Session,
    query: str,
    *,
    source_type: Literal["loan", "tender"] | None = None,
    top_k: int = 20,
    verified_only: bool = True,
    exclude_statuses: tuple[str, ...] = EXCLUDED_SOURCE_STATUSES,
) -> list[RetrievedChunk]:
    """Run PostgreSQL FTS (`ts_rank_cd`) or SQLite lexical fallback for unit tests."""
    cleaned = query.strip()
    if not cleaned or top_k <= 0:
        return []

    try:
        dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
        if dialect == "postgresql":
            prefix = "ln_%" if source_type == "loan" else ("tn_%" if source_type == "tender" else "%")
            status_clause = "s.status = 'verified'" if verified_only else "s.status NOT IN :excluded"
            sql = text(
                f"""
                SELECT
                    c.chunk_id, c.source_id, c.page, c.section, c.chunk_index, c.text,
                    s.canonical_url, s.publisher, s.retrieved_at, s.status, s.file_type,
                    ts_rank_cd(to_tsvector('english', c.text), plainto_tsquery('english', :q)) AS score
                FROM chunks c
                JOIN sources s ON c.source_id = s.source_id
                WHERE to_tsvector('english', c.text) @@ plainto_tsquery('english', :q)
                  AND s.source_id LIKE :prefix
                  AND {status_clause}
                ORDER BY score DESC, c.chunk_id ASC
                LIMIT :limit
                """
            )
            params: dict = {"q": cleaned, "prefix": prefix, "limit": top_k}
            if not verified_only:
                sql = sql.bindparams(bindparam("excluded", expanding=True))
                params["excluded"] = tuple(exclude_statuses)
            rows = db.execute(sql, params).all()
            return [_row_to_retrieved_chunk(r) for r in rows]

        # SQLite / unit-test lexical fallback (not PostgreSQL FTS)
        rows = _fetch_filtered_rows(
            db,
            source_type=source_type,
            verified_only=verified_only,
            exclude_statuses=exclude_statuses,
        )
        q_tokens = set(_tokenize(cleaned))
        if not q_tokens:
            return []

        scored: list[tuple[float, RetrievedChunk]] = []
        for row in rows:
            doc_tokens = _tokenize(row.text)
            if not doc_tokens:
                continue
            matches = sum(1 for tok in doc_tokens if tok in q_tokens)
            unique_matches = len(q_tokens.intersection(doc_tokens))
            if unique_matches == 0:
                continue
            score = unique_matches * 2.0 + matches / math.sqrt(len(doc_tokens))
            scored.append((score, _row_to_retrieved_chunk(row)))

        scored.sort(key=lambda pair: (-pair[0], pair[1].chunk_id))
        return [item for _, item in scored[:top_k]]
    except SQLAlchemyError as exc:
        raise RetrievalError(f"Keyword retrieval failed: {exc}") from exc


def semantic_search(
    db: Session,
    query_embedding: Sequence[float],
    *,
    source_type: Literal["loan", "tender"] | None = None,
    top_k: int = 20,
    embedding_model: str | None = None,
    verified_only: bool = True,
    exclude_statuses: tuple[str, ...] = EXCLUDED_SOURCE_STATUSES,
    in_memory_embeddings: dict[str, Sequence[float]] | None = None,
) -> list[RetrievedChunk]:
    """Run pgvector cosine similarity search or SQLite in-memory fallback for tests."""
    if not query_embedding or top_k <= 0:
        return []

    try:
        dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
        if dialect == "postgresql" and in_memory_embeddings is None:
            prefix = "ln_%" if source_type == "loan" else ("tn_%" if source_type == "tender" else "%")
            status_clause = "s.status = 'verified'" if verified_only else "s.status NOT IN :excluded"
            model_clause = "AND c.embedding_model = :model AND c.embedding_dim = :dim" if embedding_model else ""
            vec_literal = "[" + ",".join(f"{float(v):.8f}" for v in query_embedding) + "]"
            sql = text(
                f"""
                SELECT
                    c.chunk_id, c.source_id, c.page, c.section, c.chunk_index, c.text,
                    s.canonical_url, s.publisher, s.retrieved_at, s.status, s.file_type,
                    (c.embedding <=> CAST(:qvec AS vector)) AS distance
                FROM chunks c
                JOIN sources s ON c.source_id = s.source_id
                WHERE c.embedding IS NOT NULL
                  {model_clause}
                  AND s.source_id LIKE :prefix
                  AND {status_clause}
                ORDER BY distance ASC, c.chunk_id ASC
                LIMIT :limit
                """
            )
            params: dict = {"qvec": vec_literal, "prefix": prefix, "limit": top_k}
            if embedding_model:
                params.update(model=embedding_model, dim=len(query_embedding))
            if not verified_only:
                sql = sql.bindparams(bindparam("excluded", expanding=True))
                params["excluded"] = tuple(exclude_statuses)
            rows = db.execute(sql, params).all()
            return [_row_to_retrieved_chunk(r) for r in rows]

        # SQLite / unit-test cosine fallback
        if in_memory_embeddings is None:
            return []
        rows = _fetch_filtered_rows(
            db,
            source_type=source_type,
            verified_only=verified_only,
            exclude_statuses=exclude_statuses,
        )
        scored: list[tuple[float, RetrievedChunk]] = []
        for row in rows:
            vec = in_memory_embeddings.get(row.chunk_id)
            if vec is None:
                continue
            sim = _cosine_similarity(query_embedding, vec)
            scored.append((sim, _row_to_retrieved_chunk(row)))
        scored.sort(key=lambda pair: (-pair[0], pair[1].chunk_id))
        return [item for _, item in scored[:top_k]]
    except SQLAlchemyError as exc:
        raise RetrievalError(f"Semantic retrieval failed: {exc}") from exc


def retrieve_hybrid(
    db: Session,
    query: str,
    query_embedding: Sequence[float],
    *,
    source_type: Literal["loan", "tender"] | None = None,
    config: RetrievalConfig | None = None,
    in_memory_embeddings: dict[str, Sequence[float]] | None = None,
) -> list[RetrievedChunk]:
    """Execute keyword + semantic retrieval and combine with Reciprocal Rank Fusion."""
    cfg = config or RetrievalConfig()
    kw = keyword_search(
        db,
        query,
        source_type=source_type,
        top_k=cfg.keyword_top_k,
        verified_only=cfg.verified_only,
        exclude_statuses=cfg.exclude_statuses,
    )
    sem = semantic_search(
        db,
        query_embedding,
        source_type=source_type,
        top_k=cfg.semantic_top_k,
        embedding_model=cfg.embedding_model,
        verified_only=cfg.verified_only,
        exclude_statuses=cfg.exclude_statuses,
        in_memory_embeddings=in_memory_embeddings,
    )
    return reciprocal_rank_fusion(kw, sem, k=cfg.rrf_k, top_n=cfg.final_top_k)


def retrieve_for_plan(
    db: Session,
    plan: DiscoveryPlan,
    *,
    loan_embedding: Sequence[float],
    tender_embedding: Sequence[float],
    config: RetrievalConfig | None = None,
    in_memory_embeddings: dict[str, Sequence[float]] | None = None,
) -> dict[str, list[RetrievedChunk]]:
    """Retrieve separate loan and tender chunk lists for a `DiscoveryPlan`."""
    return {
        "loan": retrieve_hybrid(
            db,
            plan.loan_query,
            loan_embedding,
            source_type="loan",
            config=config,
            in_memory_embeddings=in_memory_embeddings,
        ),
        "tender": retrieve_hybrid(
            db,
            plan.tender_query,
            tender_embedding,
            source_type="tender",
            config=config,
            in_memory_embeddings=in_memory_embeddings,
        ),
    }
