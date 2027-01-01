"""Offline manifest / file verifier. Optional one-time local pgvector index and discovery probe."""
import argparse
import csv
import json
import os
from collections import Counter
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import chunks, sources
from app.rag.chunking import chunk_document, chunks_to_db_dicts
from app.rag.embeddings import EmbeddingConfig, GeminiEmbeddingClient, content_sha256
from app.rag.ingestion import compute_sha256, detect_file_type, load_manifest, sync_source_to_db
from app.rag.pdf_parser import parse_html_bytes, parse_pdf_bytes
from app.rag.service import discover, load_source_opportunity_map
from app.schemas.models import BusinessProfile, DiscoveryPlan

ROOT = Path(__file__).resolve().parents[2]
MANIFESTS = ROOT / "data" / "manifests"


def verify_records():
    mapping = load_source_opportunity_map()
    with (MANIFESTS / "source_verification_worksheet.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    approvals = {row["source_id"]: row for row in rows}
    docs = [r for r in load_manifest(MANIFESTS / "sources_manifest.csv")
            if r.type in ("loan", "tender") and r.validation_state == "verified"]
    ids = {r.source_id for r in docs}
    if not ids or len(docs) != len(ids) or len(rows) != len(approvals) or ids != set(mapping):
        raise ValueError("Duplicate, empty or inconsistent source IDs; review the three manifests.")
    for r in docs:
        audit = approvals.get(r.source_id, {})
        oid, kind = mapping[r.source_id]
        if not (audit.get("reviewer_decision", "").startswith("approved (")
                and audit.get("verification_status") == "verified"
                and audit.get("opportunity_id") == oid and r.type == kind
                and audit.get("official_url") == r.source_url and audit.get("sha256") == r.hash):
            raise ValueError(f"{r.source_id}: approval, type, grouping, URL or SHA-256 mismatch.")
    counts = Counter(dict(mapping.values()).values())
    print(f"Verified documents: {len(ids)}; grouped opportunities: {sum(counts.values())}; {dict(counts)}")
    return docs


def prepare_files(folder, docs):
    """Use the reviewed original bytes only. No fetching, crawling, or automatic approval."""
    pending = []
    for record in docs:
        sid = record.source_id
        files = [folder / (sid + ext) for ext in (".pdf", ".html")]
        found = [f for f in files if f.is_file()]
        if len(found) != 1:
            raise ValueError(f"{sid}: provide exactly one original .pdf or .html file.")
        data = found[0].read_bytes()
        if compute_sha256(data) != record.hash:
            raise ValueError(f"{sid}: SHA-256 mismatch. Do not override; request the reviewed bytes.")
        kind = detect_file_type(record.source_url, "", data)
        if kind != found[0].suffix[1:]:
            raise ValueError(f"{sid}: incorrect file extension.")
        doc = (parse_pdf_bytes if kind == "pdf" else parse_html_bytes)(sid, data)
        parts = chunk_document(doc)
        if not parts:
            raise ValueError(f"{sid}: no readable chunks, needs review.")
        print(f"{sid}: {len(parts)} chunks, parser {doc.parser_version}, notices={len(doc.warnings)}")
        pending.append((record, kind, chunks_to_db_dicts(parts)))
    return pending


def index_empty(db, pending, client):
    """All or nothing; do not delete, replace or append to an existing indexed corpus."""
    if db.scalar(select(chunks.c.chunk_id).limit(1)) is not None:
        raise ValueError("Expected an empty disposable index; not replacing stored data.")
    if db.scalar(select(sources.c.source_id).where(
            sources.c.source_id.in_([rec.source_id for rec, _, _ in pending])).limit(1)) is not None:
        raise ValueError("A source already exists; not overwriting it.")
    for rec, kind, batch in pending:
        sync_source_to_db(db, rec, file_type=kind)
        vectors = client.embed_documents_batch([item["text"] for item in batch])
        for row, vector in zip(batch, vectors, strict=True):
            if len(vector) != 768:
                raise ValueError("Expected vector(768).")
            row.update(embedding=vector, embedding_model=client.config.model,
                       embedding_dim=len(vector), chunk_hash=content_sha256(row["text"]))
        db.execute(chunks.insert(), batch)
    db.flush()


def local_settings():
    # No DATABASE_URL taken from a repo .env; never default to a team database.
    url = make_url(os.environ.get("DATABASE_URL", "sqlite://"))
    if (url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1"
            or url.database != "viyora_rag_test" or url.query
            or any(k.startswith("PG") for k in os.environ)):
        raise ValueError("Use the isolated local 127.0.0.1/viyora_rag_test DB only. Unset PG* overrides.")
    cfg = Settings(_env_file=None, database_url=os.environ["DATABASE_URL"])
    if cfg.app_env != "local":
        raise ValueError("Local test environment required.")
    if cfg.rag_opportunity_map:
        raise ValueError("Use the exact grouping manifest from this checkout for staging.")
    return cfg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents", type=Path, help="Directory with original <source_id>.pdf or .html files")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index-local", action="store_true", help="Send verified text to Gemini and insert into empty local DB")
    mode.add_argument("--probe", action="store_true", help="Send a synthetic query and retrieved text to the approved provider")
    args = parser.parse_args()
    docs = verify_records()
    pending = prepare_files(args.documents, docs) if args.documents else []
    if args.documents and not pending:
        raise ValueError("No documents prepared.")
    if not (args.index_local or args.probe):
        print("Offline only. No API calls or database writes.")
        return
    settings = local_settings()
    if args.index_local:
        if not pending:
            parser.error("Indexing requires --documents and all verified originals.")
        if not os.environ.get("GEMINI_API_KEY") or not os.environ.get("EMBEDDING_MODEL"):
            parser.error("Set GEMINI_API_KEY and EMBEDDING_MODEL explicitly after approval.")
        engine = create_engine(settings.database_url, hide_parameters=True)
        try:
            with Session(engine) as db, db.begin():
                if db.scalar(text("SELECT version_num FROM alembic_version")) != "0003_rag_chunk_embeddings":
                    raise ValueError("Migrate the disposable DB to revision 0003 first.")
                client = GeminiEmbeddingClient(EmbeddingConfig.from_settings(settings))
                index_empty(db, pending, client)
            print("Indexed", len(pending), "documents and", sum(len(batch) for _, _, batch in pending), "chunks.")
        finally:
            engine.dispose()
    else:
        if not settings.llm_enabled or not settings.llm_base_url.startswith("https://generativelanguage.googleapis.com/"):
            raise ValueError("Configure the approved extraction endpoint, key and model in this shell.")
        # Do not allow a repo .env to supply a different provider or DB during the probe.
        if not all(os.environ.get(k) for k in ("GEMINI_API_KEY", "LLM_MODEL", "LLM_API_KEY", "LLM_BASE_URL", "EMBEDDING_MODEL")):
            raise ValueError("Configure LLM_MODEL, LLM_BASE_URL, LLM_API_KEY and EMBEDDING_MODEL explicitly.")
        facts = json.loads((ROOT / "data" / "fixtures" / "profile.json").read_text(encoding="utf-8"))
        result = discover(BusinessProfile(profile_id="00000000-0000-4000-8000-000000000001", **facts),
                          DiscoveryPlan(loan_query="SME business loan", tender_query="tourism tender"))
        if {op.type for op in result} != {"loan", "tender"} or any(op.is_demo or not op.evidence for op in result):
            raise ValueError("Staging probe did not return both cited non-demo opportunity types.")
        for op in result:
            print(op.opportunity_id, op.state, sorted({ev.source_id for ev in op.evidence}))
        print("Probe only: review quotes, terms, missing documents and deadlines before sign-off.")


if __name__ == "__main__":
    main()
