import os
import subprocess
import sys
from pathlib import PurePosixPath
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient
from app.config import ROOT, Settings
from app.deployment import (
    RUNTIME_FILES, HostedDemoError, expected_heads, verify_deployment, verify_hosted_demo,
)
from app.db.models import Base

def mock_engine(*, rls=True, heads=None, pgvector=True):
    engine = MagicMock()
    engine.dialect.name = "postgresql"
    conn = engine.connect.return_value.__enter__.return_value
    tables = MagicMock()
    tables.all.return_value = [(name, rls) for name in set(Base.metadata.tables)|{"alembic_version"}]
    versions = MagicMock()
    versions.scalars.return_value = list(expected_heads() if heads is None else heads)
    extension = MagicMock()
    extension.scalar.return_value = pgvector
    conn.execute.side_effect = [tables, versions, extension]
    return engine

def test_deployment_preflight_accepts_valid_schema():
    verify_deployment(mock_engine())

@pytest.mark.parametrize("kwargs, reason", [
    ({"rls":False}, "Required table RLS is disabled"),
    ({"heads":{"different"}}, "Database migration revision does not match code"),
    ({"pgvector":False}, "pgvector extension missing")])
def test_deployment_preflight_rejects_invalid_schema_and_says_why(kwargs, reason, monkeypatch, capsys):
    from scripts import check_deployment
    with pytest.raises(HostedDemoError, match=reason):
        verify_deployment(mock_engine(**kwargs))
    monkeypatch.setattr(check_deployment, "Settings", deployment_settings)
    monkeypatch.setattr(check_deployment, "make_engine", lambda settings: mock_engine(**kwargs))
    assert check_deployment.main() == 1
    assert capsys.readouterr().out == f"FAIL: Deployment preflight. {reason}.\n"


def deployment_settings(**changes):
    return Settings(_env_file=None, **{**dict(
        app_env="deployment", auth_mode="supabase", supabase_url="https://synthetic.supabase.co",
        supabase_publishable_key="sb_publishable_synthetic", cors_origins="https://demo.example.org",
        database_url="postgresql+psycopg://u:p@127.0.0.1:1/x?sslmode=verify-full&sslrootcert=ca.crt"), **changes})


def test_runtime_files_are_the_ones_the_modules_read():
    from app.business_intel import enrich, service
    from app.rag.service import DEFAULT_OPPORTUNITY_MAP_PATH
    assert DEFAULT_OPPORTUNITY_MAP_PATH in RUNTIME_FILES and enrich.DATA / "readiness_steps.json" in RUNTIME_FILES
    for district in enrich.DISTRICT_CENTRES:
        for sector in enrich.CATEGORY_TAGS:
            assert service.SNAPSHOT_DIR / f"osm_{district}_{sector}.csv" in RUNTIME_FILES
    verify_hosted_demo(deployment_settings())


@pytest.mark.parametrize("content", [None, "", "{broken"])
def test_missing_or_damaged_data_file_is_named(tmp_path, content):
    path = tmp_path / "source_opportunity_map.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(HostedDemoError, match="source_opportunity_map.json"):
        verify_hosted_demo(deployment_settings(), files=[path])


def test_live_mode_cannot_be_hosted_even_without_the_start_script(monkeypatch):
    """`uvicorn app.main:app` used to skip the demo-only check that start_deployment makes."""
    from app import main
    monkeypatch.setattr(main, "verify_deployment", lambda engine: None)   # pretend the database is fine
    with pytest.raises(RuntimeError, match="startup check failed"):
        with TestClient(main.create_app(deployment_settings(data_mode="live"))):
            pass


@pytest.mark.parametrize("mode, error", [("live", "HostedDemoError"), ("demo", "OperationalError")])
def test_real_uvicorn_refuses_live_mode_under_deployment_settings(mode, error):
    """Same settings twice. Demo gets past the mode check and stops only at the unreachable database."""
    settings = deployment_settings()
    env = {**os.environ, "APP_ENV": "deployment", "AUTH_MODE": "supabase", "DATA_MODE": mode,
           "SUPABASE_URL": settings.supabase_url, "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_synthetic",
           "CORS_ORIGINS": settings.cors_origins, "DATABASE_URL": settings.database_url}
    done = subprocess.run([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "0"],
                          cwd=ROOT / "backend", env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode != 0 and "Uvicorn running" not in done.stderr
    assert f'"error_type": "{error}"' in done.stdout


@pytest.mark.parametrize("failed", [True, False])
def test_hosted_start_stops_on_a_failed_preflight_and_never_migrates(monkeypatch, failed):
    import runpy
    import uvicorn
    from alembic import command
    from scripts import check_deployment
    started = []
    monkeypatch.setattr(check_deployment, "main", lambda: int(failed))
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: started.append((app, options)))
    monkeypatch.setattr(command, "upgrade", lambda *a, **k: pytest.fail("hosted start must not migrate"))
    monkeypatch.setenv("PORT", "9001")
    if failed:
        with pytest.raises(SystemExit) as stopped:
            runpy.run_module("scripts.start_deployment", run_name="__main__")
        assert stopped.value.code == 1 and started == []
    else:
        runpy.run_module("scripts.start_deployment", run_name="__main__")
        assert started == [("app.main:app", dict(host="0.0.0.0", port=9001, workers=1, access_log=False))]


def test_default_docker_image_uses_the_hosted_start():
    stages = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8").split("\nFROM ")
    assert stages[-1].startswith("base AS hosted") and 'CMD ["python","-m","scripts.start_deployment"]' in stages[-1]
    assert "alembic upgrade" not in stages[-1] and "COPY backend/alembic/ " not in stages[-1]
    assert ["ENV APP_ENV=deployment\n" in stage for stage in stages] == [False, False, False, True]  # header, base, local, hosted


def test_docker_allowlist_admits_the_code_and_data_but_no_private_files():
    from test_hosted_image import SENTINELS
    lines = [line for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    rules = [PurePosixPath(line[1:]) for line in lines[1:]]
    assert lines[0] == "*" and all(line.startswith("!") for line in lines[1:])
    # Wildcards only for Python files in a named folder, so this simple matching is exact.
    assert all("*" not in str(rule.parent) and ("*" not in rule.name or rule.name == "*.py") for rule in rules)

    def admitted(name):
        path = PurePosixPath(name)
        return any(path.parent == rule.parent and (path.name == rule.name or rule.name == "*.py" and path.suffix == ".py")
                   for rule in rules)
    backend = ROOT / "backend"
    needed = [*RUNTIME_FILES, backend / "requirements.txt", backend / "alembic.ini", backend / "alembic" / "env.py",
              *(path for folder in ("app", "scripts", "alembic/versions") for path in (backend / folder).rglob("*.py"))]
    assert [path.name for path in needed if not admitted(path.relative_to(ROOT).as_posix())] == []
    assert [name for name in SENTINELS if admitted(name)] == []
