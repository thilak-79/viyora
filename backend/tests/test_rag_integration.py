"""Member 1 checks: offline provider doubles, real service adapters, optional real pgvector."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Base, chunks, sources
from app.integrations.live import LiveServices
from app.main import create_app
from app.rag import service
from app.rag.embeddings import GeminiEmbeddingClient
from app.rag.retrieval import keyword_search, semantic_search

ROOT = Path(__file__).resolve().parents[2]
QUOTE = "Bakery businesses must be registered to apply for this loan."
VECTOR = [1.0] + [0.0] * 767


def seed(db, sid, *, status="verified", model="gemini-embedding-001"):
    db.execute(sources.insert().values(
        source_id=sid, canonical_url=f"https://example.org/{sid}.pdf",
        title="Test document", publisher="Test publisher", sha256="f"*64,
        retrieved_at=datetime.now(timezone.utc), status=status, file_type="pdf",
    ))
    db.execute(chunks.insert().values(
        chunk_id=sid+"_chunk", source_id=sid, page=1, chunk_index=0,
        text=QUOTE, embedding=VECTOR, embedding_dim=768, embedding_model=model,
    ))


def test_offline_discovery_to_ranking_finance_and_exports(tmp_path, monkeypatch):
    # Route the real adapter to an isolated SQLite corpus. No remote calls or keys.
    for key in ("all_proxy", "http_proxy", "https_proxy"):
        monkeypatch.delenv(key, raising=False)
        monkeypatch.delenv(key.upper(), raising=False)
    cfg = Settings(_env_file=None, database_url=f"sqlite:///{tmp_path/'rag.db'}",
                   data_mode="live", app_env="local", auth_mode="session", gemini_api_key="mock",
                   llm_base_url="https://example.org", llm_api_key="offline", llm_model="offline")
    monkeypatch.setattr(service, "Settings", lambda: cfg)
    monkeypatch.setattr(GeminiEmbeddingClient, "embed_query", lambda self, query: VECTOR)
    monkeypatch.setattr(LiveServices, "enrich", lambda self, profile: {})
    quote = QUOTE
    def provider(self, url, **kwargs):
        assert url == "https://example.org/chat/completions"
        req = kwargs["json"]
        if QUOTE in str(req):
            draft = {
                "title": "Integration test loan", "provider": "Test publisher", "state": "unknown",
                "rules": [{"rule_id": "r1", "field": "registered", "operator": "eq",
                           "expected": True, "mandatory": True, "evidence_ids": ["e1"]}],
                "evidence": [{"evidence_id": "e1", "chunk_id": "ln_003_chunk", "quote": quote}],
            }
        else:
            draft = {"loan_query": "bakery", "tender_query": "bakery"}
        return httpx.Response(200, request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": json.dumps(draft)}}]})

    monkeypatch.setattr(httpx.Client, "post", provider)
    monkeypatch.setattr(httpx, "post", lambda url, **kwargs: provider(None, url, **kwargs))
    app = create_app(cfg)
    Base.metadata.create_all(app.state.engine)
    with Session(app.state.engine) as db:
        seed(db, "ln_003")
        seed(db, "ln_004", status="unverified")
        db.commit()

    fixtures = ROOT / "data" / "fixtures"
    def fixture(name):
        return json.loads((fixtures / (name+".json")).read_text(encoding="utf-8"))
    owner = {"X-Viyora-Session": str(uuid4())}
    stranger = {"X-Viyora-Session": str(uuid4())}
    with TestClient(app) as client:
        profile = client.request("POST", "/api/v1/profiles", headers=owner, json=fixture("profile"))
        assert profile.status_code == 201
        body = {"profile_id": profile.json()["profile_id"], "scenario": fixture("scenario")}
        accepted = client.request("POST", "/api/v1/assessments", headers=owner, json=body)
        assert accepted.status_code == 202
        url = "/api/v1/assessments/" + accepted.json()["run_id"]
        result = client.get(url, headers=owner).json()
        assert result["state"] == "completed", result["warnings"]
        assert result["data_mode"] == "live"
        opp, = result["opportunities"]
        assert not opp["is_demo"] and opp["type"] == "loan"
        assert opp["opportunity_id"] == service.load_source_opportunity_map()["ln_003"][0]
        assert opp["evidence"][0]["source_id"] == "ln_003"
        assert opp["evidence"][0]["quote"] == QUOTE
        assert result["results"][0]["status"] == "potentially_ineligible"
        assert result["financial_scenarios"][0]["monthly_payment_lkr"] == "10000.00"
        ranking = client.get(url + "/ranking", headers=owner).json()
        assert ranking["ranked_opportunities"][0]["opportunity_id"] == opp["opportunity_id"]
        report = client.get(url + "/report", headers=owner)
        assert report.status_code == 200 and opp["title"] in report.text
        pdf = client.get(url + "/report/pdf", headers=owner)
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
        for path in ("", "/ranking", "/report", "/report/pdf"):
            assert client.get(url + path).status_code == 401
            assert client.get(url + path, headers=stranger).status_code == 404

        # A fabricated quote must never create an opportunity or trigger a demo fallback.
        quote = "This quote does not exist in any of the indexed sources."
        bad = client.request("POST", "/api/v1/assessments", headers=owner, json=body)
        assert bad.status_code == 202
        result = client.get("/api/v1/assessments/"+bad.json()["run_id"], headers=owner).json()
        assert result["opportunities"] == [] and result["state"] in ("partial", "failed")


@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="Needs disposable migrated pgvector DB")
def test_pgvector_and_fts_against_migrated_chunks():
    engine = create_engine(os.environ["TEST_POSTGRES_URL"], hide_parameters=True)
    try:
        indexes = {idx["name"] for idx in inspect(engine).get_indexes("chunks")}
        assert {"ix_chunks_embedding_hnsw", "ix_chunks_text_fts"} <= indexes
        with Session(engine) as db:
            # Shadow the real tables for this transaction; no committed fixtures.
            db.execute(text("CREATE TEMP TABLE sources (LIKE public.sources INCLUDING ALL) ON COMMIT DROP"))
            db.execute(text("CREATE TEMP TABLE chunks (LIKE public.chunks INCLUDING ALL) ON COMMIT DROP"))
            seed(db, "ln_003")
            seed(db, "tn_003")
            seed(db, "ln_004", status="unverified")
            seed(db, "ln_005", model="different-model")
            found = keyword_search(db, "Bakery", source_type="tender")
            assert [x.source_id for x in found] == ["tn_003"]
            hits = semantic_search(db, VECTOR, source_type="loan", embedding_model="gemini-embedding-001")
            assert [x.source_id for x in hits] == ["ln_003"]
            assert keyword_search(db, "Bakery", verified_only=False, exclude_statuses=("verified",))[0].source_id == "ln_004"
            assert semantic_search(db, VECTOR, verified_only=False, exclude_statuses=("verified",))[0].source_id == "ln_004"
    finally:
        engine.dispose()


def test_manifest_file_preflight_and_atomic_indexer(tmp_path):
    from types import SimpleNamespace
    from sqlalchemy import func, select
    from scripts.rag_corpus import index_empty, prepare_files, verify_records
    from app.rag.ingestion import compute_sha256

    actual = verify_records()
    assert len(actual) == 15
    doc = b"<html><body><h1>Loan</h1><p>Approved fixture for bakery owners. Applicants must submit a current business plan and a valid business registration certificate. The committee will review this example application against the attached eligibility rules.</p></body></html>"
    fixture = actual[0].model_copy(update={"source_url": "https://example.org/test.html",
                                           "hash": compute_sha256(doc)})
    path = tmp_path / (fixture.source_id + ".html")
    path.write_bytes(doc+b"x")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        prepare_files(tmp_path, [fixture])
    path.write_bytes(doc)
    pending = prepare_files(tmp_path, [fixture])
    fake = SimpleNamespace(config=SimpleNamespace(model="test-model"),
                           embed_documents_batch=lambda texts: [VECTOR]*len(texts))
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        index_empty(db, pending, fake)
        row = db.execute(select(chunks)).first()
        assert len(row.embedding) == row.embedding_dim == 768 and len(row.chunk_hash) == 64
        assert row.embedding_model == "test-model"
        with pytest.raises(ValueError, match="not replacing"):
            index_empty(db, pending, fake)
        assert db.scalar(select(func.count()).select_from(sources)) == 1
    engine.dispose()


def test_staging_guards_and_embedding_config(monkeypatch):
    from app.rag.embeddings import EmbeddingConfig
    from scripts.rag_corpus import local_settings
    from pydantic import ValidationError
    cfg = Settings(_env_file=None, llm_api_key="unrelated", gemini_api_key="",
                   llm_base_url="https://example.org")
    assert not EmbeddingConfig.from_settings(cfg).api_key
    with pytest.raises(ValidationError):
        Settings(_env_file=None, embedding_dimension=3072)
    for database in ("sqlite://", "postgresql+psycopg://example.org/viyora_rag_test",
                     "postgresql+psycopg://127.0.0.1/postgres",
                     "postgresql+psycopg://127.0.0.1/viyora_rag_test?host=example.org"):
        monkeypatch.setenv("DATABASE_URL", database)
        with pytest.raises(ValueError, match="isolated"):
            local_settings()
