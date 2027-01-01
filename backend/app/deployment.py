"""Read-only startup gate for the controlled single-instance demo deployment."""
import json
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.config import ROOT
from app.db.models import Base

# Read from disk at runtime. A Docker build from the wrong folder leaves out data/ without any error.
RUNTIME_FILES = (
    ROOT / "data" / "manifests" / "source_opportunity_map.json",
    *(ROOT / "data" / f"osm_kandy_{sector}{suffix}"
      for sector in ("bakery", "grocery", "tailoring") for suffix in (".csv", ".meta.json")),
    Path(__file__).parent / "business_intel" / "data" / "readiness_steps.json",
)


class HostedDemoError(RuntimeError):
    """Messages are fixed text or repository file names, so they are safe to print."""


def verify_hosted_demo(settings, files=RUNTIME_FILES):
    """Every hosted start goes through this, whichever command launched the app."""
    if settings.data_mode != "demo":
        raise HostedDemoError("Live adapters have not been validated for this demo deployment")
    bad = []
    for path in files:
        try:
            content = path.read_text(encoding="utf-8")
            if not content.strip() or (path.suffix == ".json" and not json.loads(content)):
                raise ValueError
        except (OSError, ValueError):
            bad.append(path.name)
    if bad:
        raise HostedDemoError("Missing or unreadable data files: " + ", ".join(bad))


def expected_heads():
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    return set(ScriptDirectory.from_config(config).get_heads())


def verify_deployment(engine):
    if engine.dialect.name != "postgresql":
        raise HostedDemoError("Deployment requires PostgreSQL")
    required = set(Base.metadata.tables) | {"alembic_version"}
    with engine.connect() as conn:
        rls = dict(conn.execute(text(
            "SELECT tablename, rowsecurity FROM pg_catalog.pg_tables WHERE schemaname='public'"
        )).all())
        if not required <= set(rls):
            raise HostedDemoError("Required database tables missing")
        if not all(rls[name] for name in required):
            raise HostedDemoError("Required table RLS is disabled")
        heads = set(conn.execute(text("SELECT version_num FROM public.alembic_version")).scalars())
        if heads != expected_heads():
            raise HostedDemoError("Database migration revision does not match code")
        if not conn.execute(text(
            "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_extension WHERE extname='vector')"
        )).scalar():
            raise HostedDemoError("pgvector extension missing")
