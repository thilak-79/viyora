"""Read-only startup gate for the controlled single-instance demo deployment."""
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.db.models import Base


def expected_heads():
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    return set(ScriptDirectory.from_config(config).get_heads())


def verify_deployment(engine):
    if engine.dialect.name != "postgresql":
        raise RuntimeError("Deployment requires PostgreSQL")
    required = set(Base.metadata.tables) | {"alembic_version"}
    with engine.connect() as conn:
        rls = dict(conn.execute(text(
            "SELECT tablename, rowsecurity FROM pg_catalog.pg_tables WHERE schemaname='public'"
        )).all())
        if not required <= set(rls):
            raise RuntimeError("Required database tables missing")
        if not all(rls[name] for name in required):
            raise RuntimeError("Required table RLS is disabled")
        heads = set(conn.execute(text("SELECT version_num FROM public.alembic_version")).scalars())
        if heads != expected_heads():
            raise RuntimeError("Database migration revision does not match code")
        if not conn.execute(text(
            "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_extension WHERE extname='vector')"
        )).scalar():
            raise RuntimeError("pgvector extension missing")
