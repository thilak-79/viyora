"""The real hosted image against a disposable PostgreSQL 17 + pgvector container.

Runs only with Docker and RUN_CONTAINER_TESTS=1 (the hosted-image CI job sets it):
    python -m pytest -rs tests/test_hosted_image.py
Everything is synthetic and removed afterwards. The app containers sit on an internal Docker
network without internet, so Supabase and AI providers cannot be reached even by mistake.
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.config import ROOT
from app.deployment import RUNTIME_FILES
from scripts.rehearse_migration import alembic

pytestmark = pytest.mark.skipif(os.environ.get("RUN_CONTAINER_TESTS") != "1",
                                reason="needs Docker and RUN_CONTAINER_TESTS=1")

LABEL = "viyora-hosted-test"   # CI removes leftovers by this label even if Python is killed
RUN = uuid4().hex[:8]
DATABASE_IMAGE = "pgvector/pgvector:pg17"
PASSWORD = uuid4().hex
MARK = "VIYORA_SENTINEL_NOT_A_SECRET"
SENTINELS = (
    ".env", "backend/.env", "backend/app/.env.production", "data/.env", "backend/app/private.pdf",
    "backend/app/business_intel/data/customer.json", "backend/app/rag/originals/ln_001.pdf",
    "data/originals/tn_003.pdf", "data/manifests/reviewers.xlsx", "data/fixtures/real_customer.json",
    "backend/viyora.db", "backend/app/viyora_public.dump", "backend/scripts/backup.sql", "data/osm_kandy_bakery.dump",
    "data/osm_kandy_customers.csv", "backend/app/server.key", "backend/alembic/versions/server.pem",
    "backend/app/supabase-ca.crt", "data/client.p12",
)
REVISIONS = ScriptDirectory.from_config(Config(str(ROOT / "backend" / "alembic.ini")))
HEAD = REVISIONS.get_current_head()
ONE_BEHIND = REVISIONS.get_revision(HEAD).down_revision
UVICORN = ("uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000")
# RLS on synthetic tables, only to satisfy the preflight. It has no policies and says nothing about
# which policies Production has or needs.
FIXTURE_RLS = """DO $$ DECLARE t text; BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
  END LOOP; END $$"""


def run(*command, check=True, timeout=120):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, timeout=timeout)
    if check and done.returncode:
        pytest.fail(f"{' '.join(map(str, command[:3]))} failed:\n{done.stdout[-2000:]}{done.stderr[-4000:]}")
    return done


def until(check, seconds, what):
    """Bounded wait. `check` returns a value when ready, otherwise None."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if (value := check()) is not None:
            return value
        time.sleep(0.5)
    pytest.fail(f"Timed out after {seconds}s: {what}")


def make_certificates(folder, host):
    """A one-day CA and a server certificate for one host name."""
    (folder / "san.ext").write_text(f"subjectAltName=DNS:{host}\n")
    for command in (
        ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=Viyora test CA",
         "-keyout", "ca.key", "-out", "ca.crt"],
        ["req", "-newkey", "rsa:2048", "-nodes", "-subj", f"/CN={host}", "-keyout", "server.key", "-out", "server.csr"],
        ["x509", "-req", "-in", "server.csr", "-CA", "ca.crt", "-CAkey", "ca.key", "-CAcreateserial", "-days", "1",
         "-extfile", "san.ext", "-out", "server.crt"],
    ):
        done = subprocess.run(["openssl", *command], cwd=folder, capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr


def hosted_settings(database_url):
    """Complete and valid. APP_ENV is left out on purpose: the image must supply it."""
    return {"DATABASE_URL": database_url, "AUTH_MODE": "supabase", "DATA_MODE": "demo",
            "SUPABASE_URL": "https://synthetic.supabase.co", "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_synthetic",
            "CORS_ORIGINS": "https://demo.example.org"}


@pytest.fixture(scope="module")
def workspace():
    with tempfile.TemporaryDirectory(prefix="viyora-hosted-") as folder:
        yield Path(folder)


@pytest.fixture(scope="module")
def images(workspace):
    """Build both stages from a copy of this checkout with sentinel files added."""
    context = workspace / "context"
    listed = run("git", "-C", ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                 "--", ".dockerignore", "backend", "data").stdout.split("\0")
    files = {name for name in listed if name and (ROOT / name).is_file()}
    for name in files:
        (context / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, context / name)
    for name in SENTINELS:
        assert not (context / name).exists(), name
        (context / name).parent.mkdir(parents=True, exist_ok=True)
        (context / name).write_text(MARK)
    tags = {stage: f"{LABEL}:{stage}-{RUN}" for stage in ("hosted", "local")}
    try:
        # No --target for hosted: this must be what a host builds by default.
        for stage, extra in (("hosted", []), ("local", ["--target", "local"])):
            run("docker", "build", "-f", context / "backend" / "Dockerfile", "-t", tags[stage], *extra, context, timeout=600)
        yield tags, files
    finally:
        run("docker", "image", "rm", "-f", *tags.values(), check=False)


class Stack:
    """One PostgreSQL container, plus the app containers started against it."""

    def __init__(self, image, certificates):
        self.image, self.certificates = image, certificates
        self.network, self.server = f"{LABEL}-{RUN}", f"{LABEL}-db-{RUN}"
        self.containers = []

    def start_server(self):
        run("docker", "network", "create", "--internal", "--label", LABEL, self.network)
        self.containers.append(self.server)
        # PostgreSQL accepts a key file only if its own user owns it, so copy the mounted one first.
        run("docker", "run", "-d", "--name", self.server, "--label", LABEL, "-p", "127.0.0.1::5432",
            "-e", f"POSTGRES_PASSWORD={PASSWORD}", "-v", f"{self.certificates}:/certs:ro", "--entrypoint", "sh",
            DATABASE_IMAGE, "-ec",
            "install -o postgres -g postgres -m 600 /certs/server.key /tmp/server.key; "
            "install -o postgres -g postgres -m 644 /certs/server.crt /tmp/server.crt; "
            "exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/server.crt -c ssl_key_file=/tmp/server.key",
            timeout=300)
        run("docker", "network", "connect", "--alias", "db", self.network, self.server)

        def ready():
            self.stop_if_exited(self.server)
            # Over TCP: the temporary server used during initialisation listens only on a socket.
            answer = run("docker", "exec", self.server, "pg_isready", "-h", "127.0.0.1", "-U", "postgres", check=False)
            return True if answer.returncode == 0 else None
        until(ready, 90, "PostgreSQL did not become ready")
        self.port = run("docker", "port", self.server, "5432/tcp").stdout.split()[0].rsplit(":", 1)[1]

    def sql(self, database, statement):
        return run("docker", "exec", self.server, "psql", "-U", "postgres", "-d", database, "-v", "ON_ERROR_STOP=1",
                   "-Atc", statement).stdout.strip()

    def migrate(self, database, revision):
        """The operator's step, from the checkout. Never done by the hosted image."""
        alembic(f"postgresql+psycopg://postgres:{PASSWORD}@127.0.0.1:{self.port}/{database}", "upgrade", revision)

    def provision(self, revision):
        name = f"synthetic_{uuid4().hex[:8]}"
        self.sql("postgres", f"CREATE DATABASE {name}")
        self.migrate(name, revision)
        self.sql(name, FIXTURE_RLS)
        return name

    def revision(self, database):
        return self.sql(database, "SELECT version_num FROM public.alembic_version").splitlines()

    def start(self, database=None, command=(), **changes):
        name = f"{LABEL}-app-{uuid4().hex[:8]}"
        settings = {} if database is None else {**hosted_settings(
            f"postgresql+psycopg://postgres:{PASSWORD}@db:5432/{database}"
            "?sslmode=verify-full&sslrootcert=/certs/ca.crt"), **changes}
        self.containers.append(name)
        run("docker", "run", "-d", "--name", name, "--label", LABEL, "--network", self.network,
            "-v", f"{self.certificates / 'ca.crt'}:/certs/ca.crt:ro",
            *(part for item in settings.items() for part in ("-e", "=".join(item))), self.image, *command)
        return name

    def logs(self, name):
        done = run("docker", "logs", name, check=False)
        return done.stdout + done.stderr

    def stop_if_exited(self, name):
        running, code = run("docker", "inspect", "-f", "{{.State.Running}} {{.State.ExitCode}}", name).stdout.split()
        if running != "true":
            pytest.fail(f"{name} exited early with code {code}:\n{self.logs(name)[-4000:]}")

    def healthy(self, name):
        probe = ("import urllib.request as u; r = u.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3); "
                 "print(r.status, r.read().decode())")

        def answer():
            self.stop_if_exited(name)
            done = run("docker", "exec", name, "python", "-c", probe, check=False, timeout=20)
            return done.stdout if done.returncode == 0 else None   # refused connection or an error status
        status, body = until(answer, 60, f"no healthy answer from {name}").split(" ", 1)
        body = json.loads(body)
        assert (status, body["database"], body["data_mode"]) == ("200", "ready", "demo")

    def refused(self, name):
        """The container must stop by itself with an error, and must never have served requests."""
        try:
            code = int(run("docker", "wait", name, timeout=60).stdout)
        except subprocess.TimeoutExpired:
            pytest.fail(f"{name} kept running instead of refusing:\n{self.logs(name)[-4000:]}")
        logs = self.logs(name)
        assert code != 0 and "Uvicorn running" not in logs, logs[-4000:]
        return logs

    def remove(self):
        run("docker", "rm", "-f", "-v", *self.containers, check=False)
        run("docker", "network", "rm", self.network, check=False)


@pytest.fixture(scope="module")
def stack(images, workspace):
    certificates = workspace / "certificates"
    certificates.mkdir()
    make_certificates(certificates, "db")
    stack = Stack(images[0]["hosted"], certificates)
    try:
        stack.start_server()
        yield stack
    finally:
        stack.remove()


def image_files(image):
    found = run("docker", "run", "--rm", "--label", LABEL, "--network", "none", "--entrypoint", "find", image,
                "/srv", "-type", "f").stdout
    return {line.removeprefix("/srv/") for line in found.splitlines()}


def test_images_hold_only_the_expected_files(images):
    tags, files = images
    runtime = {path.relative_to(ROOT).as_posix() for path in RUNTIME_FILES}
    hosted = runtime | {"backend/requirements.txt", "backend/alembic.ini",
                        "backend/scripts/check_deployment.py", "backend/scripts/start_deployment.py"}
    hosted |= {name for name in files if name.startswith(("backend/app/", "backend/alembic/versions/"))}
    local = {name for name in files if name.startswith(("backend/", "data/")) and not name.startswith("backend/tests/")}
    local -= {"backend/Dockerfile", "backend/.dockerignore"}
    assert image_files(tags["hosted"]) == hosted
    assert image_files(tags["local"]) == local
    for image in tags.values():   # by content too, in case a sentinel was copied under another name
        found = run("docker", "run", "--rm", "--label", LABEL, "--network", "none", "--entrypoint", "grep", image,
                    "-rl", MARK, "/srv", check=False)
        assert (found.returncode, found.stdout) == (1, "")


def test_only_the_hosted_stage_defaults_to_deployment(images):
    config = {stage: json.loads(run("docker", "image", "inspect", "-f", "{{json .Config}}", tag).stdout)
              for stage, tag in images[0].items()}
    assert "APP_ENV=deployment" in config["hosted"]["Env"]
    assert config["hosted"]["Cmd"] == ["python", "-m", "scripts.start_deployment"]
    assert not any(item.startswith("APP_ENV=") for item in config["local"]["Env"])
    assert "alembic upgrade head" in config["local"]["Cmd"][-1]


@pytest.mark.parametrize("command", [(), UVICORN], ids=["default command", "direct uvicorn"])
def test_hosted_demo_starts_over_verified_tls(stack, command):
    database = stack.provision(HEAD)
    stack.healthy(stack.start(database, command))
    connections = stack.sql(database, "SELECT count(*) > 0, bool_and(s.ssl) FROM pg_stat_activity a "
                                      "JOIN pg_stat_ssl s USING (pid) "
                                      "WHERE a.datname = current_database() AND a.client_addr IS NOT NULL")
    assert connections == "t|t"
    assert stack.revision(database) == [HEAD]


def test_refuses_a_database_one_revision_behind(stack):
    database = stack.provision(ONE_BEHIND)
    logs = stack.refused(stack.start(database))
    assert "FAIL: Deployment preflight. Database migration revision does not match code." in logs
    assert stack.revision(database) == [ONE_BEHIND]
    # Change only the revision: the same settings now start, so nothing else caused the refusal.
    stack.migrate(database, HEAD)
    stack.healthy(stack.start(database))


@pytest.mark.parametrize("table", ["profiles", "alembic_version"])
def test_refuses_a_required_table_without_rls(stack, table):
    database = stack.provision(HEAD)
    stack.sql(database, f"ALTER TABLE public.{table} DISABLE ROW LEVEL SECURITY")
    logs = stack.refused(stack.start(database))
    assert "FAIL: Deployment preflight. Required table RLS is disabled." in logs
    assert stack.revision(database) == [HEAD]
    # Change only this table's RLS: the same settings now start.
    stack.sql(database, f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
    stack.healthy(stack.start(database))
    assert stack.revision(database) == [HEAD]


def test_direct_uvicorn_refuses_live_mode(stack):
    """The same database and command start in demo mode in the test above."""
    database = stack.provision(HEAD)
    logs = stack.refused(stack.start(database, UVICORN, DATA_MODE="live"))
    assert '"error_type": "HostedDemoError"' in logs
    assert stack.revision(database) == [HEAD]


def test_direct_uvicorn_without_any_settings_is_refused(stack):
    assert "Deployment requires Supabase authentication" in stack.refused(stack.start(command=UVICORN))
