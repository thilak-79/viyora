"""Tests for hybrid retrieval, filtering, citation metadata, and DB error handling."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, chunks as chunks_table, sources as sources_table
from app.rag.retrieval import (
    RetrievalConfig,
    RetrievalError,
    keyword_search,
    retrieve_for_plan,
    retrieve_hybrid,
    semantic_search,
)
from app.schemas.models import DiscoveryPlan


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    now = datetime(2026, 12, 26, tzinfo=timezone.utc)

    with Session() as db:
        db.execute(
            sources_table.insert(),
            [
                {
                    "source_id": "ln_003",
                    "canonical_url": "https://www.peoplesbank.lk/wp-content/uploads/2025/02/Business-Power-English.pdf",
                    "title": "Business Power SME",
                    "publisher": "People's Bank",
                    "sha256": "1" * 64,
                    "retrieved_at": now,
                    "effective_date": None,
                    "status": "verified",
                    "file_type": "pdf",
                },
                {
                    "source_id": "ln_004",
                    "canonical_url": "https://www.peoplesbank.lk/wp-content/uploads/2025/02/SPARK-English.pdf",
                    "title": "People's SPARK",
                    "publisher": "People's Bank",
                    "sha256": "2" * 64,
                    "retrieved_at": now,
                    "effective_date": None,
                    "status": "unverified",
                    "file_type": "pdf",
                },
                {
                    "source_id": "ln_005",
                    "canonical_url": "https://www.peoplesbank.lk/old-smed.pdf",
                    "title": "Old SMED",
                    "publisher": "People's Bank",
                    "sha256": "3" * 64,
                    "retrieved_at": now,
                    "effective_date": None,
                    "status": "superseded",
                    "file_type": "pdf",
                },
                {
                    "source_id": "tn_002",
                    "canonical_url": "https://www.health.gov.lk/tender.pdf",
                    "title": "PHNO Tender",
                    "publisher": "Ministry of Health",
                    "sha256": "4" * 64,
                    "retrieved_at": now,
                    "effective_date": None,
                    "status": "verified",
                    "file_type": "pdf",
                },
            ],
        )
        db.execute(
            chunks_table.insert(),
            [
                {
                    "chunk_id": "ln_003_c0000_aaa",
                    "source_id": "ln_003",
                    "page": 1,
                    "section": "Eligibility",
                    "chunk_index": 0,
                    "text": "Business Power SME loan for agriculture and bakery manufacturing businesses.",
                    "embedding_model": "gemini-embedding-001",
                },
                {
                    "chunk_id": "ln_004_c0000_bbb",
                    "source_id": "ln_004",
                    "page": 1,
                    "section": "Eligibility",
                    "chunk_index": 0,
                    "text": "SPARK loan for bakery startups.",
                    "embedding_model": "gemini-embedding-001",
                },
                {
                    "chunk_id": "ln_005_c0000_ccc",
                    "source_id": "ln_005",
                    "page": 1,
                    "section": "Eligibility",
                    "chunk_index": 0,
                    "text": "Superseded SME bakery loan terms.",
                    "embedding_model": "gemini-embedding-001",
                },
                {
                    "chunk_id": "tn_002_c0000_ddd",
                    "source_id": "tn_002",
                    "page": 2,
                    "section": "Scope",
                    "chunk_index": 0,
                    "text": "Tender for healthcare training and bakery catering services.",
                    "embedding_model": "gemini-embedding-001",
                },
            ],
        )
        db.commit()
        yield db


def test_verified_and_type_filtering(db_session):
    # Unverified (ln_004) and superseded (ln_005) and tenders (tn_002) excluded for verified loan query
    kw = keyword_search(db_session, "bakery SME loan", source_type="loan", verified_only=True)
    assert [c.chunk_id for c in kw] == ["ln_003_c0000_aaa"]
    assert kw[0].publisher == "People's Bank"
    assert kw[0].page == 1
    assert kw[0].section == "Eligibility"
    assert "Business-Power-English.pdf" in kw[0].source_url


def test_semantic_search_and_hybrid_plan_separation(db_session):
    embeddings = {
        "ln_003_c0000_aaa": [0.9, 0.1, 0.0],
        "tn_002_c0000_ddd": [0.1, 0.9, 0.0],
    }
    sem_loan = semantic_search(
        db_session,
        [1.0, 0.0, 0.0],
        source_type="loan",
        verified_only=True,
        in_memory_embeddings=embeddings,
    )
    assert [c.chunk_id for c in sem_loan] == ["ln_003_c0000_aaa"]

    plan = DiscoveryPlan(
        loan_query="bakery SME loan Sri Lanka",
        tender_query="healthcare training tender Sri Lanka",
    )
    results = retrieve_for_plan(
        db_session,
        plan,
        loan_embedding=[1.0, 0.0, 0.0],
        tender_embedding=[0.0, 1.0, 0.0],
        config=RetrievalConfig(keyword_top_k=20, semantic_top_k=20, final_top_k=10, verified_only=True),
        in_memory_embeddings=embeddings,
    )
    assert [c.source_id for c in results["loan"]] == ["ln_003"]
    assert [c.source_id for c in results["tender"]] == ["tn_002"]


def test_empty_results_and_db_failure_handling(db_session):
    assert keyword_search(db_session, "nonexistent_xyz_term", source_type="loan") == []
    assert (
        retrieve_hybrid(
            db_session,
            "nonexistent_xyz_term",
            [0.0, 0.0, 1.0],
            source_type="loan",
            in_memory_embeddings={},
        )
        == []
    )

    broken_db = MagicMock()
    broken_db.bind = None
    broken_db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("db down"))
    with pytest.raises(RetrievalError, match="Keyword retrieval failed"):
        keyword_search(broken_db, "bakery", source_type="loan")
