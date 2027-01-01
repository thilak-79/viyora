"""Rehearse migration 0003 on a DISPOSABLE restored copy: upgrade, check, roll back, upgrade.

Run from backend/:   python -m scripts.rehearse_migration
Needs REHEARSAL_DATABASE_URL pointing at 127.0.0.1 and a database named viyora_restore_test.
It refuses every other target and never reads DATABASE_URL or .env. Rolling back deletes the
embedding columns, so this script must never be changed to accept a shared database.
"""
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.deployment import expected_heads, verify_deployment

BACKEND = Path(__file__).resolve().parents[1]
DATABASE = "viyora_restore_test"
BEFORE, AFTER = "0002_shared_sources", "0003_rag_chunk_embeddings"
NEW_COLUMNS = {"embedding", "embedding_dim", "chunk_hash"}
NEW_INDEXES = {"ix_chunks_embedding_hnsw": ("USING hnsw", "vector_cosine_ops"),
               "ix_chunks_text_fts": ("USING gin", "to_tsvector(")}


def disposable_url(env):
    url = make_url(env.get("REHEARSAL_DATABASE_URL") or "sqlite://")
    if (url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1" or url.database != DATABASE
            or url.query or any(name.startswith("PG") for name in env)):
        raise ValueError(f"Only 127.0.0.1/{DATABASE} is allowed, without URL options or PG* variables.")
    return url.render_as_string(hide_password=False)


def alembic(url, *command):
    # Real settings must not reach Alembic: explicit values win over any .env file.
    env = {**os.environ, "DATABASE_URL": url, "APP_ENV": "local", "AUTH_MODE": "session", "DATA_MODE": "demo"}
    done = subprocess.run([sys.executable, "-m", "alembic", *command], cwd=BACKEND, env=env,
                          capture_output=True, text=True)
    if done.returncode:
        reason = (done.stderr.strip().splitlines() or ["no output"])
        detail = next((line for line in reason if line.startswith("psycopg.errors")), reason[-1])
        raise RuntimeError(f"alembic {' '.join(command)} failed: {detail}")


def old_columns(conn):
    """Columns of every public table, without the ones that 0003 adds."""
    rows = conn.execute(text(
        "SELECT c.relname, a.attname FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid "
        "WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r' AND a.attnum > 0 "
        "AND NOT a.attisdropped AND c.relname <> 'alembic_version' ORDER BY c.relname, a.attnum")).all()
    result = {}
    for table, column in rows:
        if not (table == "chunks" and column in NEW_COLUMNS):
            result.setdefault(table, []).append(column)
    return result


def state(engine):
    """Revision, row counts, content fingerprints and RLS, comparable before and after."""
    with engine.connect() as conn:
        quote = conn.dialect.identifier_preparer.quote
        tables = {}
        for table, names in old_columns(conn).items():
            row = f"ROW({', '.join(quote(name) for name in names)})::text"
            tables[table] = tuple(conn.execute(text(
                f"SELECT count(*), coalesce(md5(string_agg(md5({row}), '' ORDER BY md5({row}))), '') "
                f"FROM public.{quote(table)}")).one())
        rls = {table: enabled for table, enabled in conn.execute(text(
            "SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname = 'public'"))}
        revision = conn.execute(text("SELECT version_num FROM public.alembic_version")).scalars().all()
    return revision, tables, rls


def added(engine):
    """Columns and indexes of 0003 that exist now."""
    with engine.connect() as conn:
        types = conn.execute(text(
            "SELECT attname, format_type(atttypid, atttypmod) FROM pg_attribute "
            "WHERE attrelid = 'public.chunks'::regclass AND attnum > 0 AND NOT attisdropped")).all()
        indexes = conn.execute(text(
            "SELECT c.relname, i.indisvalid, pg_get_indexdef(i.indexrelid) FROM pg_index i "
            "JOIN pg_class c ON c.oid = i.indexrelid WHERE i.indrelid = 'public.chunks'::regclass")).all()
    return ({name: kind for name, kind in types if name in NEW_COLUMNS},
            {name: (valid, definition) for name, valid, definition in indexes if name in NEW_INDEXES})


def require(condition, message):
    if not condition:
        raise RuntimeError(f"expected: {message}")
    print("[OK]", message)


def check_upgraded(engine, before):
    revision, tables, rls = state(engine)
    types, indexes = added(engine)
    require(revision == [AFTER], f"revision is {AFTER}")
    require(types.get("embedding", "").endswith("vector(768)"), "embedding column is vector(768)")
    require({"embedding_dim", "chunk_hash"} <= set(types), "embedding_dim and chunk_hash exist")
    for name, parts in NEW_INDEXES.items():
        valid, definition = indexes.get(name, (False, ""))
        require(valid and all(part in definition for part in parts), f"{name} is valid ({', '.join(parts)})")
    require(tables == before[1], "every table keeps the same rows and content")
    require(rls == before[2], "RLS settings are unchanged")
    vector = "[1" + ",0" * 767 + "]"
    with engine.connect() as conn:   # prove the column works, then discard the synthetic rows
        conn.execute(text("INSERT INTO sources (source_id, canonical_url, title, publisher, sha256, retrieved_at, status) "
                          "VALUES ('rehearsal_x', 'https://example.org/x', 'SYNTHETIC', 'SYNTHETIC', 'x', now(), 'unverified')"))
        conn.execute(text("INSERT INTO chunks (chunk_id, source_id, chunk_index, text, embedding) "
                          "VALUES ('rehearsal_x', 'rehearsal_x', 0, 'SYNTHETIC', CAST(:v AS vector))"), {"v": vector})
        distance = conn.execute(text("SELECT embedding <=> CAST(:v AS vector) FROM chunks "
                                     "WHERE chunk_id = 'rehearsal_x'"), {"v": vector}).scalar()
        conn.rollback()
    require(distance == 0, "a 768-number vector can be stored and searched")


def rehearse(url):
    require(expected_heads() == {AFTER}, f"{AFTER} is the newest migration in this checkout")
    engine = create_engine(url, hide_parameters=True)
    try:
        before = state(engine)
        require(before[0] == [BEFORE], f"the restored copy starts at {BEFORE}")
        print("     rows:", {table: count for table, (count, _) in before[1].items()})
        print("\nFirst upgrade")
        alembic(url, "upgrade", "head")
        check_upgraded(engine, before)
        print("\nRollback")
        alembic(url, "downgrade", BEFORE)
        require(state(engine) == before, "revision, rows, content and RLS are back to the start")
        require(added(engine) == ({}, {}), "new columns and indexes are gone")
        print("\nUpgrade after rollback")
        alembic(url, "upgrade", "head")
        check_upgraded(engine, before)
        print("\nDeployment check")
        verify_deployment(engine)
        print("[OK] tables, RLS, revision and pgvector pass the hosted preflight")
    finally:
        engine.dispose()


def main():
    try:
        rehearse(disposable_url(os.environ))
        print("\nPASS: rehearsal on the disposable copy. This does not approve a shared database change.")
        return 0
    except Exception as exc:
        detail = exc if type(exc) in (ValueError, RuntimeError) else type(exc).__name__
        print(f"\nFAIL: {detail}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
