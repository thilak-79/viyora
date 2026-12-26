"""Tests for page-aware and section-aware chunking and DB compatibility."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, chunks as chunks_table, sources as sources_table
from app.rag.chunking import chunk_document, chunks_to_db_dicts
from app.rag.ingestion import ManifestRecord, sync_source_to_db
from app.rag.pdf_parser import ParsedDocument, ParsedPage


def _sample_doc() -> ParsedDocument:
    long_p1 = " ".join(f"Requirement clause {i} applies to Sri Lankan SMEs." for i in range(40))
    long_p2 = " ".join(f"Document item {i} must be certified by an officer." for i in range(25))
    return ParsedDocument(
        source_id="ln_001",
        file_type="pdf",
        title="SMED Scheme",
        pages=[
            ParsedPage(page=1, section="Eligibility", text=long_p1, raw_text=long_p1),
            ParsedPage(page=2, section="Documents", text=long_p2, raw_text=long_p2),
        ],
    )


def test_deterministic_chunk_ids_and_traceability():
    doc = _sample_doc()
    c1 = chunk_document(
        doc,
        chunk_size=300,
        chunk_overlap=50,
        source_url="https://www.peoplesbank.lk/roastoth/2025/02/SMED-English.pdf",
        publisher="People's Bank",
        retrieved_at="2026-12-24",
    )
    c2 = chunk_document(
        doc,
        chunk_size=300,
        chunk_overlap=50,
        source_url="https://www.peoplesbank.lk/roastoth/2025/02/SMED-English.pdf",
        publisher="People's Bank",
        retrieved_at="2026-12-24",
    )
    assert len(c1) > 2
    assert [x.chunk_id for x in c1] == [x.chunk_id for x in c2]
    assert [x.chunk_index for x in c1] == list(range(len(c1)))
    assert all(x.source_id == "ln_001" for x in c1)
    assert all(x.publisher == "People's Bank" for x in c1)
    assert all(x.source_url == "https://www.peoplesbank.lk/roastoth/2025/02/SMED-English.pdf" for x in c1)
    # Page 1 chunks never mix with Page 2 chunks
    p1_chunks = [x for x in c1 if x.page == 1]
    p2_chunks = [x for x in c1 if x.page == 2]
    assert p1_chunks and all(x.section == "Eligibility" for x in p1_chunks)
    assert p2_chunks and all(x.section == "Documents" for x in p2_chunks)


def test_chunk_size_and_overlap():
    doc = _sample_doc()
    chunks = chunk_document(doc, chunk_size=250, chunk_overlap=40)
    p1_chunks = [c for c in chunks if c.page == 1]
    assert len(p1_chunks) >= 2
    assert all(len(c.text) <= 250 for c in chunks)
    # Verify overlap exists between consecutive chunks on the same page
    tail_words = p1_chunks[0].text.split()[-3:]
    assert any(w in p1_chunks[1].text for w in tail_words)


def test_chunks_compatible_with_db_table():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    doc = _sample_doc()
    chunks = chunk_document(doc, chunk_size=400, chunk_overlap=50)
    rows = chunks_to_db_dicts(chunks, embedding_model=None)

    record = ManifestRecord(
        source_id="ln_001",
        source_url="https://www.peoplesbank.lk/roastoth/2025/02/SMED-English.pdf",
        publisher="People's Bank",
        title="SMED Scheme",
        retrieved_at="2026-12-24",
        hash="b" * 64,
        type="loan",
    )

    with Session() as db:
        sync_source_to_db(db, record, file_type="pdf")
        db.execute(chunks_table.insert(), rows)
        db.commit()
        stored = db.execute(select(chunks_table).where(chunks_table.c.source_id == "ln_001")).all()
        assert len(stored) == len(rows)
