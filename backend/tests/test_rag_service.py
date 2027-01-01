"""End-to-end discovery service, caching, and Module 4 compatibility tests."""

from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.db.models import Base, chunks as chunks_table, sources as sources_table
from app.eligibility.service import evaluate
from app.integrations.live import LiveServices
from app.rag.extractor import CacheKey, ExtractionCache
from app.rag.service import CorpusNotReadyError, MAX_OPPORTUNITIES_PER_RUN, discover_with_dependencies
from app.schemas.models import BusinessProfile, DiscoveryPlan, Evidence, Opportunity, Rule


def _profile() -> BusinessProfile:
    return BusinessProfile(
        profile_id=uuid4(),
        business_name="Kandy Artisan Bakery",
        sector="Bakery",
        idea="Expand commercial bakery operations",
        district="Kandy",
        business_stage="operating",
        registered=True,
        capital_lkr=500000,
        loan_request_lkr=2000000,
        years_operating=3,
        documents=["business_registration", "business_plan"],
    )


def _setup_db(*, verified: bool = True, include_multi_doc_tender: bool = True):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    now = datetime(2026, 12, 26, tzinfo=timezone.utc)

    with Session() as db:
        src_rows = [
            {
                "source_id": "ln_003",
                "canonical_url": "https://www.peoplesbank.lk/wp-content/uploads/2025/02/Business-Power-English.pdf",
                "title": "Business Power SME",
                "publisher": "People's Bank",
                "sha256": "a" * 64,
                "retrieved_at": now,
                "effective_date": None,
                "status": "verified" if verified else "unverified",
                "file_type": "pdf",
            },
            {
                "source_id": "ln_004",
                "canonical_url": "https://www.peoplesbank.lk/wp-content/uploads/2025/02/SPARK-English.pdf",
                "title": "SPARK",
                "publisher": "People's Bank",
                "sha256": "b" * 64,
                "retrieved_at": now,
                "effective_date": None,
                "status": "unverified",
                "file_type": "pdf",
            },
        ]
        chunk_rows = [
            {
                "chunk_id": "ln_003_c0000_1",
                "source_id": "ln_003",
                "page": 1,
                "section": "Eligibility",
                "chunk_index": 0,
                "text": "Bakery SME loan requires Business Registration and 2 years operating.",
                "embedding_model": "gemini-embedding-001",
            },
            {
                "chunk_id": "ln_004_c0000_1",
                "source_id": "ln_004",
                "page": 1,
                "section": "Eligibility",
                "chunk_index": 0,
                "text": "Unverified SPARK bakery loan.",
                "embedding_model": "gemini-embedding-001",
            },
        ]
        if include_multi_doc_tender:
            src_rows.extend(
                [
                    {
                        "source_id": "tn_003",
                        "canonical_url": "https://www.sltda.gov.lk/ad.pdf",
                        "title": "SLTDA Ad",
                        "publisher": "SLTDA",
                        "sha256": "c" * 64,
                        "retrieved_at": now,
                        "effective_date": None,
                        "status": "verified" if verified else "unverified",
                        "file_type": "pdf",
                    },
                    {
                        "source_id": "tn_006",
                        "canonical_url": "https://www.sltda.gov.lk/bid.pdf",
                        "title": "SLTDA Bid Doc",
                        "publisher": "SLTDA",
                        "sha256": "d" * 64,
                        "retrieved_at": now,
                        "effective_date": None,
                        "status": "verified" if verified else "unverified",
                        "file_type": "pdf",
                    },
                ]
            )
            chunk_rows.extend(
                [
                    {
                        "chunk_id": "tn_003_c0000_1",
                        "source_id": "tn_003",
                        "page": 1,
                        "section": "IFB",
                        "chunk_index": 0,
                        "text": "SLTDA invites bids for Tourism Awards Consultant.",
                        "embedding_model": "gemini-embedding-001",
                    },
                    {
                        "chunk_id": "tn_006_c0000_1",
                        "source_id": "tn_006",
                        "page": 1,
                        "section": "RFP",
                        "chunk_index": 0,
                        "text": "Valid Supplier Registration is mandatory for all bidders.",
                        "embedding_model": "gemini-embedding-001",
                    },
                ]
            )
        db.execute(sources_table.insert(), src_rows)
        db.execute(chunks_table.insert(), chunk_rows)
        db.commit()
    return Session


def test_discover_end_to_end_caching_dedup_and_module4_compatibility():
    Session = _setup_db(verified=True, include_multi_doc_tender=True)
    now = datetime(2026, 12, 26, tzinfo=timezone.utc)
    settings = Settings(llm_model="gemini-2.5-flash", llm_api_key=SecretStr("k"))
    cache = ExtractionCache()
    extract_calls = []

    def fake_extract(*, opportunity_id, opportunity_type, chunks, trusted_sources, settings):
        extract_calls.append(opportunity_id)
        if opportunity_type == "loan":
            return Opportunity(
                opportunity_id=opportunity_id,
                type="loan",
                title="Business Power SME",
                provider="People's Bank",
                state="unknown",
                is_demo=False,
                rules=[
                    Rule(
                        rule_id="r1",
                        field="documents",
                        operator="document_present",
                        expected="business_registration",
                        mandatory=True,
                        evidence_ids=["ev1"],
                    ),
                    Rule(
                        rule_id="r2",
                        field="years_operating",
                        operator="gte",
                        expected=2,
                        mandatory=True,
                        evidence_ids=["ev1"],
                    ),
                ],
                evidence=[
                    Evidence(
                        evidence_id="ev1",
                        source_id="ln_003",
                        source_url=trusted_sources["ln_003"].canonical_url,
                        page=1,
                        quote="Bakery SME loan requires Business Registration and 2 years operating.",
                        retrieved_at=now,
                        section="Eligibility",
                    )
                ],
            )
        return Opportunity(
            opportunity_id=opportunity_id,
            type="tender",
            title="Tourism Awards Consultant",
            provider="SLTDA",
            state="active",
            is_demo=False,
            rules=[
                Rule(
                    rule_id="r1",
                    field="documents",
                    operator="document_present",
                    expected="supplier_registration",
                    mandatory=True,
                    evidence_ids=["ev1"],
                )
            ],
            evidence=[
                Evidence(
                    evidence_id="ev1",
                    source_id="tn_006",
                    source_url=trusted_sources["tn_006"].canonical_url,
                    page=1,
                    quote="Valid Supplier Registration is mandatory for all bidders.",
                    retrieved_at=now,
                    section="RFP",
                )
            ],
        )

    plan = DiscoveryPlan(loan_query="bakery SME loan", tender_query="Tourism Awards Consultant tender")
    embeddings = {
        "ln_003_c0000_1": [1.0, 0.0],
        "tn_003_c0000_1": [0.0, 1.0],
        "tn_006_c0000_1": [0.0, 1.0],
    }

    with Session() as db:
        opps = discover_with_dependencies(
            _profile(),
            plan,
            db=db,
            settings=settings,
            embed_query_fn=lambda q: [1.0, 0.0] if "loan" in q else [0.0, 1.0],
            extract_fn=fake_extract,
            cache=cache,
            source_map={
                "ln_003": ("opp_ln_003", "loan"),
                "tn_003": ("opp_tn_sltda_awards", "tender"),
                "tn_006": ("opp_tn_sltda_awards", "tender"),
            },
            in_memory_embeddings=embeddings,
        )
        # Second call reuses cache
        opps_cached = discover_with_dependencies(
            _profile(),
            plan,
            db=db,
            settings=settings,
            embed_query_fn=lambda q: [1.0, 0.0] if "loan" in q else [0.0, 1.0],
            extract_fn=fake_extract,
            cache=cache,
            source_map={
                "ln_003": ("opp_ln_003", "loan"),
                "tn_003": ("opp_tn_sltda_awards", "tender"),
                "tn_006": ("opp_tn_sltda_awards", "tender"),
            },
            in_memory_embeddings=embeddings,
        )

    # Multi-document tender (tn_003 + tn_006) deduplicated into 1 tender; unverified ln_004 excluded
    assert [o.opportunity_id for o in opps] == ["opp_ln_003", "opp_tn_sltda_awards"]
    assert all(o.is_demo is False for o in opps)
    assert extract_calls == ["opp_ln_003", "opp_tn_sltda_awards"]
    assert opps_cached == opps

    # Module 4 compatibility: evaluate() runs cleanly on every discovered opportunity
    loan_res = evaluate(_profile(), opps[0])
    tender_res = evaluate(_profile(), opps[1])
    assert loan_res.status == "potentially_eligible"
    assert tender_res.status == "potentially_ineligible"
    assert tender_res.missing_documents == ["supplier_registration"]


def test_corpus_not_ready_and_empty_match_behavior():
    UnverifiedSession = _setup_db(verified=False)
    settings = Settings(llm_model="gemini-2.5-flash", llm_api_key=SecretStr("k"))
    plan = DiscoveryPlan(loan_query="bakery", tender_query="catering")

    with UnverifiedSession() as db:
        with pytest.raises(CorpusNotReadyError, match="No verified official sources"):
            discover_with_dependencies(
                _profile(),
                plan,
                db=db,
                settings=settings,
                embed_query_fn=lambda q: [1.0, 0.0],
            )

    VerifiedSession = _setup_db(verified=True, include_multi_doc_tender=False)
    with VerifiedSession() as db:
        empty = discover_with_dependencies(
            _profile(),
            DiscoveryPlan(loan_query="quantum spacecraft", tender_query="submarine"),
            db=db,
            settings=settings,
            embed_query_fn=lambda q: [0.0, 1.0],
            in_memory_embeddings={},
        )
        assert empty == []


def test_live_services_adapter_compatibility():
    with patch("app.rag.service.discover", return_value=[]):
        out = LiveServices().discover(_profile(), DiscoveryPlan(loan_query="loan", tender_query="tender"))
        assert out == []
    assert MAX_OPPORTUNITIES_PER_RUN == 50


def test_cached_opportunity_revalidated_against_expired_deadline():
    Session = _setup_db(verified=True, include_multi_doc_tender=False)
    now = datetime(2026, 12, 26, tzinfo=timezone.utc)
    past_deadline = datetime(2026, 12, 20, tzinfo=timezone.utc)
    settings = Settings(llm_model="gemini-2.5-flash", llm_api_key=SecretStr("k"))
    cache = ExtractionCache()

    import hashlib
    from app.rag.extractor import EXTRACTOR_PROMPT_VERSION, CacheKey
    from app.rag.pdf_parser import PARSER_VERSION

    stale_opp = Opportunity(
        opportunity_id="opp_ln_003",
        type="loan",
        title="Business Power SME",
        provider="People's Bank",
        state="active",
        deadline_at=past_deadline,
        is_demo=False,
        rules=[],
        evidence=[
            Evidence(
                evidence_id="ev1",
                source_id="ln_003",
                source_url="https://www.peoplesbank.lk/wp-content/uploads/2025/02/Business-Power-English.pdf",
                page=1,
                quote="Bakery SME loan requires Business Registration and 2 years operating.",
                retrieved_at=now,
                section="Eligibility",
            )
        ],
    )
    chunks_digest = hashlib.sha256(
        b"ln_003_c0000_1:Bakery SME loan requires Business Registration and 2 years operating."
    ).hexdigest()
    cache.put(
        CacheKey(
            opportunity_id="opp_ln_003",
            source_hashes=(("ln_003", "a" * 64),),
            llm_model="gemini-2.5-flash",
            prompt_version=EXTRACTOR_PROMPT_VERSION,
            parser_version=PARSER_VERSION,
            chunks_digest=chunks_digest,
        ),
        stale_opp,
    )

    with Session() as db:
        out = discover_with_dependencies(
            _profile(),
            DiscoveryPlan(loan_query="bakery SME loan", tender_query="none"),
            db=db,
            settings=settings,
            embed_query_fn=lambda q: [1.0, 0.0],
            cache=cache,
            source_map={"ln_003": ("opp_ln_003", "loan")},
            in_memory_embeddings={"ln_003_c0000_1": [1.0, 0.0]},
        )
    assert len(out) == 1
    assert out[0].state == "closed"


def test_cache_invalidates_when_parser_version_or_chunk_digest_changes():
    k1 = CacheKey(
        opportunity_id="opp_ln_006",
        source_hashes=(("ln_006", "f" * 64),),
        llm_model="gemini-2.5-flash",
        parser_version="v1.1",
        chunks_digest="old_digest",
    )
    k2 = CacheKey(
        opportunity_id="opp_ln_006",
        source_hashes=(("ln_006", "f" * 64),),
        llm_model="gemini-2.5-flash",
        parser_version="v1.2",
        chunks_digest="new_digest",
    )
    cache = ExtractionCache()
    now = datetime(2026, 12, 26, tzinfo=timezone.utc)
    dummy = Opportunity(
        opportunity_id="opp_ln_006",
        type="loan",
        title="BOC Green",
        provider="Bank of Ceylon",
        state="unknown",
        is_demo=False,
        rules=[],
        evidence=[
            Evidence(
                evidence_id="ev1",
                source_id="ln_006",
                source_url="https://www.boc.lk/green-loans",
                page=None,
                quote="Valid Sri Lankan business.",
                retrieved_at=now,
            )
        ],
    )
    cache.put(k1, dummy)
    assert cache.get(k1) is dummy
    assert cache.get(k2) is None
