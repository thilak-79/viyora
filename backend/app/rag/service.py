"""Module 3 Discovery Service (`discover(profile, plan) -> list[Opportunity]`).

Dynamically imported by `app.integrations.live.LiveServices`.
Combines hybrid RAG retrieval, source-to-opportunity grouping, versioned
extraction caching, Gemini structured extraction, and strict citation
validation. Never silently substitutes synthetic/demo data.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Literal, Sequence

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import chunks as chunks_table, sources as sources_table
from app.db.session import make_engine, make_session_factory
from app.rag.embeddings import EmbeddingConfig, GeminiEmbeddingClient
from app.rag.extractor import (
    EXTRACTOR_PROMPT_VERSION,
    CacheKey,
    ExtractionCache,
    extract_opportunity,
)
from app.rag.fusion import RetrievedChunk
from app.rag.pdf_parser import PARSER_VERSION
from app.rag.retrieval import RetrievalConfig, RetrievalError, retrieve_for_plan
from app.rag.validators import (
    TrustedChunkRecord,
    TrustedSourceRecord,
    validate_opportunity_extraction,
)
from app.schemas.models import BusinessProfile, DiscoveryPlan, Opportunity

logger = logging.getLogger(__name__)

MAX_OPPORTUNITIES_PER_RUN = 50
DEFAULT_OPPORTUNITY_MAP_PATH = (
    Path(__file__).resolve().parents[3] / "data" / "manifests" / "source_opportunity_map.json"
)


class CorpusNotReadyError(RuntimeError):
    """Raised when no verified & indexed source corpus is available for live discovery."""


def load_source_opportunity_map(
    map_path: Path | str = DEFAULT_OPPORTUNITY_MAP_PATH,
) -> dict[str, tuple[str, Literal["loan", "tender"]]]:
    """Map each `source_id` to `(opportunity_id, type)` for multi-document grouping."""
    path = Path(map_path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    mapping: dict[str, tuple[str, Literal["loan", "tender"]]] = {}
    for entry in data.get("opportunities", []):
        opp_id = entry["opportunity_id"]
        opp_type = entry["type"]
        for sid in entry.get("source_ids", []):
            if sid in mapping:
                raise ValueError("Source cannot be assigned to two opportunity groups")
            mapping[sid] = (opp_id, opp_type)
    return mapping


def _load_verified_corpus_metadata(
    db: Session,
) -> tuple[dict[str, TrustedSourceRecord], dict[str, list[TrustedChunkRecord]], dict[str, str]]:
    """Load verified sources, their chunks, and SHA-256 hashes from the DB."""
    try:
        src_rows = db.execute(
            select(sources_table).where(sources_table.c.status == "verified")
        ).all()
        if not src_rows:
            raise CorpusNotReadyError(
                "No verified official sources found in database. Complete source verification before live discovery."
            )

        trusted_sources: dict[str, TrustedSourceRecord] = {}
        source_hashes: dict[str, str] = {}
        for row in src_rows:
            retrieved = row.retrieved_at
            if retrieved.tzinfo is None:
                retrieved = retrieved.replace(tzinfo=timezone.utc)
            trusted_sources[row.source_id] = TrustedSourceRecord(
                source_id=row.source_id,
                canonical_url=row.canonical_url,
                file_type=row.file_type or "pdf",
                retrieved_at=retrieved,
                status=row.status,
            )
            source_hashes[row.source_id] = row.sha256

        chunk_rows = db.execute(
            select(chunks_table.c.source_id, chunks_table.c.chunk_id, chunks_table.c.page,
                   chunks_table.c.section, chunks_table.c.text, chunks_table.c.chunk_index)
            .where(chunks_table.c.source_id.in_(list(trusted_sources.keys())))
            .order_by(chunks_table.c.source_id, chunks_table.c.chunk_index)
        ).all()
        if not chunk_rows:
            raise CorpusNotReadyError("Verified sources have no indexed chunks in database.")

        chunks_by_source: dict[str, list[TrustedChunkRecord]] = {}
        for crow in chunk_rows:
            chunks_by_source.setdefault(crow.source_id, []).append(
                TrustedChunkRecord(
                    chunk_id=crow.chunk_id,
                    source_id=crow.source_id,
                    page=crow.page,
                    section=crow.section,
                    text=crow.text,
                )
            )
        return trusted_sources, chunks_by_source, source_hashes
    except SQLAlchemyError as exc:
        raise RetrievalError(f"Failed to load corpus metadata from database: {exc}") from exc


def discover_with_dependencies(
    profile: BusinessProfile,
    plan: DiscoveryPlan,
    *,
    db: Session,
    settings: Settings,
    embed_query_fn: Callable[[str], Sequence[float]],
    extract_fn: Callable[..., Opportunity] = extract_opportunity,
    cache: ExtractionCache | None = None,
    source_map: dict[str, tuple[str, Literal["loan", "tender"]]] | None = None,
    in_memory_embeddings: dict[str, Sequence[float]] | None = None,
    retrieval_config: RetrievalConfig | None = None,
) -> list[Opportunity]:
    """Core discovery pipeline with injectable dependencies for deterministic testing."""
    trusted_sources, chunks_by_source, source_hashes = _load_verified_corpus_metadata(db)
    opp_map = source_map if source_map is not None else load_source_opportunity_map()

    loan_vec = embed_query_fn(plan.loan_query)
    tender_vec = embed_query_fn(plan.tender_query)

    retrieved_by_type = retrieve_for_plan(
        db,
        plan,
        loan_embedding=loan_vec,
        tender_embedding=tender_vec,
        config=retrieval_config or RetrievalConfig(verified_only=True),
        in_memory_embeddings=in_memory_embeddings,
    )

    # Group matched retrieved chunks into genuine opportunities without mixing loans & tenders
    matched_groups: dict[str, tuple[Literal["loan", "tender"], set[str]]] = {}
    for expected_type in ("loan", "tender"):
        for hit in retrieved_by_type[expected_type]:
            if hit.source_id not in trusted_sources:
                continue
            if hit.source_id in opp_map:
                opp_id, mapped_type = opp_map[hit.source_id]
                if mapped_type != expected_type:
                    continue
            else:
                if source_map is not None:
                    # Live discovery passes an explicit reviewed map. Do not invent IDs.
                    continue
                opp_id = f"opp_{hit.source_id}"
            if opp_id not in matched_groups:
                matched_groups[opp_id] = (expected_type, set())
            matched_groups[opp_id][1].add(hit.source_id)

    if not matched_groups:
        return []

    # Expand multi-document groups (e.g., tn_003 + tn_006) to include all verified sibling sources
    opp_to_all_sources: dict[str, set[str]] = {}
    for sid, (oid, _) in opp_map.items():
        if sid in trusted_sources:
            opp_to_all_sources.setdefault(oid, set()).add(sid)

    active_cache = cache or ExtractionCache()
    opportunities: list[Opportunity] = []
    seen_opp_ids: set[str] = set()

    for opp_id, (opp_type, hit_sources) in matched_groups.items():
        if len(opportunities) >= MAX_OPPORTUNITIES_PER_RUN:
            break
        if opp_id in seen_opp_ids:
            continue

        group_source_ids = sorted(opp_to_all_sources.get(opp_id, hit_sources))
        group_chunks: list[TrustedChunkRecord] = []
        for sid in group_source_ids:
            group_chunks.extend(chunks_by_source.get(sid, []))
        if not group_chunks:
            continue

        chunks_digest = hashlib.sha256(
            "".join(f"{c.chunk_id}:{c.text}" for c in group_chunks).encode("utf-8")
        ).hexdigest()
        cache_key = CacheKey(
            opportunity_id=opp_id,
            source_hashes=tuple((sid, source_hashes[sid]) for sid in group_source_ids),
            llm_model=settings.llm_model or "unconfigured",
            prompt_version=EXTRACTOR_PROMPT_VERSION,
            parser_version=PARSER_VERSION,
            chunks_digest=chunks_digest,
        )
        cached = active_cache.get(cache_key)
        group_chunk_map = {c.chunk_id: c for c in group_chunks}
        if cached is None:
            raw_opp = extract_fn(
                opportunity_id=opp_id,
                opportunity_type=opp_type,
                chunks=group_chunks,
                trusted_sources=trusted_sources,
                settings=settings,
            )
            report = validate_opportunity_extraction(
                raw_opp,
                trusted_sources=trusted_sources,
                trusted_chunks=group_chunk_map,
                allowed_source_ids=set(group_source_ids),
                now=datetime.now(timezone.utc),
            )
            validated = report.opportunity
            active_cache.put(cache_key, validated)
        else:
            # Always revalidate cached opportunities against current source metadata & deadline
            report = validate_opportunity_extraction(
                cached,
                trusted_sources=trusted_sources,
                trusted_chunks=group_chunk_map,
                allowed_source_ids=set(group_source_ids),
                now=datetime.now(timezone.utc),
            )
            validated = report.opportunity

        seen_opp_ids.add(opp_id)
        opportunities.append(validated)

    return opportunities[:MAX_OPPORTUNITIES_PER_RUN]


def discover(profile: BusinessProfile, plan: DiscoveryPlan) -> list[Opportunity]:
    """Mandatory Module 3 service entrypoint called by `LiveServices.discover`."""
    settings = Settings()
    source_map = load_source_opportunity_map(settings.rag_opportunity_map or DEFAULT_OPPORTUNITY_MAP_PATH)
    if not source_map:
        raise CorpusNotReadyError("Source grouping manifest missing or empty; mount data/manifests.")
    embed_client = GeminiEmbeddingClient(EmbeddingConfig.from_settings(settings))
    engine = make_engine(settings)
    try:
        factory = make_session_factory(engine)
        with factory() as db:
            return discover_with_dependencies(
                profile,
                plan,
                db=db,
                settings=settings,
                embed_query_fn=embed_client.embed_query,
                retrieval_config=RetrievalConfig(embedding_model=embed_client.config.model),
                source_map=source_map,
            )
    finally:
        engine.dispose()
