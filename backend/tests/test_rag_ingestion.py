"""Tests for official source ingestion, manifest management, and DB sync."""

from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, sources as sources_table
from app.rag.ingestion import (
    ManifestRecord,
    SourceIngestionError,
    compute_sha256,
    fetch_document,
    load_manifest,
    register_fetched_source,
    sync_source_to_db,
)


def _sample_manifest_row(source_id: str = "rs_001", **overrides) -> dict:
    data = {
        "source_id": source_id,
        "source_url": "https://www.ird.gov.lk/example.pdf",
        "publisher": "Inland Revenue Department",
        "title": "Taxpayer registration guidelines",
        "retrieved_at": "2026-12-22",
        "effective_date": "",
        "hash": "a" * 64,
        "type": "readiness",
        "parser_version": "",
        "validation_state": "unverified",
        "notes": "",
    }
    data.update(overrides)
    return data


def test_load_valid_manifest_and_preserve_other_modules(tmp_path: Path):
    manifest = tmp_path / "sources_manifest.csv"
    fetched_bytes = b"%PDF-1.4\nSample loan scheme"
    fetched = fetch_document(
        "https://www.peoplesbank.lk/loan.pdf",
        client=httpx.Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, content=fetched_bytes, headers={"Content-Type": "application/pdf"})
            )
        ),
    )

    # Seed with existing rs_001 record
    from app.rag.ingestion import save_manifest

    save_manifest(manifest, [ManifestRecord.model_validate(_sample_manifest_row("rs_001"))])

    record, added = register_fetched_source(
        manifest,
        canonical_url="https://www.peoplesbank.lk/loan.pdf",
        publisher="People's Bank",
        title="SME Loan Scheme",
        source_type="loan",
        prefix="ln",
        fetched=fetched,
    )
    assert added is True
    assert record.source_id == "ln_001"
    loaded = load_manifest(manifest)
    assert [r.source_id for r in loaded] == ["rs_001", "ln_001"]


def test_invalid_source_metadata_rejected():
    with pytest.raises(Exception):
        ManifestRecord.model_validate(_sample_manifest_row(source_url="ftp://invalid.example.com/a.pdf"))
    with pytest.raises(Exception):
        ManifestRecord.model_validate(_sample_manifest_row(hash="not-a-sha256"))
    with pytest.raises(Exception):
        ManifestRecord.model_validate(_sample_manifest_row(source_id="bad id!"))


def test_sha256_and_duplicate_detection(tmp_path: Path):
    manifest = tmp_path / "sources_manifest.csv"
    payload = b"%PDF-1.4\nExact same content"
    digest = compute_sha256(payload)
    assert len(digest) == 64

    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, content=payload, headers={"Content-Type": "application/pdf"})
    )
    with httpx.Client(transport=transport) as client:
        f1 = fetch_document("https://example.lk/doc.pdf", client=client)
        f2 = fetch_document("https://example.lk/doc.pdf", client=client)

    rec1, added1 = register_fetched_source(
        manifest,
        canonical_url="https://example.lk/doc.pdf",
        publisher="Test Bank",
        title="Loan 1",
        source_type="loan",
        prefix="ln",
        fetched=f1,
    )
    rec2, added2 = register_fetched_source(
        manifest,
        canonical_url="https://example.lk/doc.pdf",
        publisher="Test Bank",
        title="Loan 1",
        source_type="loan",
        prefix="ln",
        fetched=f2,
    )
    assert added1 is True
    assert added2 is False
    assert rec1.source_id == rec2.source_id
    assert len(load_manifest(manifest)) == 1


def test_source_version_change_marks_previous_superseded(tmp_path: Path):
    manifest = tmp_path / "sources_manifest.csv"
    t1 = httpx.MockTransport(lambda req: httpx.Response(200, content=b"%PDF-1.4 v1", headers={"Content-Type": "application/pdf"}))
    t2 = httpx.MockTransport(lambda req: httpx.Response(200, content=b"%PDF-1.4 v2", headers={"Content-Type": "application/pdf"}))

    with httpx.Client(transport=t1) as c1:
        f1 = fetch_document("https://example.lk/scheme.pdf", client=c1)
    with httpx.Client(transport=t2) as c2:
        f2 = fetch_document("https://example.lk/scheme.pdf", client=c2)

    r1, _ = register_fetched_source(
        manifest,
        canonical_url="https://example.lk/scheme.pdf",
        publisher="Test Bank",
        title="Scheme",
        source_type="loan",
        prefix="ln",
        fetched=f1,
    )
    r2, added = register_fetched_source(
        manifest,
        canonical_url="https://example.lk/scheme.pdf",
        publisher="Test Bank",
        title="Scheme",
        source_type="loan",
        prefix="ln",
        fetched=f2,
    )
    assert added is True
    assert r2.source_id == "ln_002"
    rows = {r.source_id: r for r in load_manifest(manifest)}
    assert rows[r1.source_id].validation_state == "superseded"
    assert rows[r2.source_id].validation_state == "unverified"
    assert "new version of same URL" in rows[r2.source_id].notes


def test_network_error_and_timeout_handling():
    def raise_timeout(request):
        raise httpx.ReadTimeout("timed out", request=request)

    def raise_connect_error(request):
        raise httpx.ConnectError("connection refused", request=request)

    with httpx.Client(transport=httpx.MockTransport(raise_timeout)) as client:
        with pytest.raises(SourceIngestionError, match="Failed to fetch"):
            fetch_document("https://example.lk/slow.pdf", max_retries=2, client=client)

    with httpx.Client(transport=httpx.MockTransport(raise_connect_error)) as client:
        with pytest.raises(SourceIngestionError, match="Failed to fetch"):
            fetch_document("https://example.lk/down.pdf", max_retries=1, client=client)


def test_sync_source_to_db_compatibility():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    record = ManifestRecord.model_validate(_sample_manifest_row("ln_001", type="loan"))

    with Session() as db:
        sync_source_to_db(db, record, file_type="pdf")
        db.commit()
        row = db.execute(select(sources_table).where(sources_table.c.source_id == "ln_001")).first()
        assert row is not None
        assert row.publisher == "Inland Revenue Department"
        assert row.status == "unverified"
        assert row.file_type == "pdf"
