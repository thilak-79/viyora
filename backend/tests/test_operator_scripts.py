import re

import pytest

from scripts.readonly_target_check import SQL, project_refs
from scripts.rehearse_migration import disposable_url

GOOD = "postgresql+psycopg://postgres:x@127.0.0.1:5433/viyora_restore_test"


@pytest.mark.parametrize("env", [
    {}, {"DATABASE_URL": GOOD}, {"REHEARSAL_DATABASE_URL": GOOD, "PGHOST": "db.example.org"},
    *({"REHEARSAL_DATABASE_URL": url} for url in (
        "sqlite:///x.db", GOOD.replace("127.0.0.1", "db.synthetic.supabase.co"), GOOD.replace("127.0.0.1", "localhost"),
        GOOD.replace("viyora_restore_test", "postgres"), GOOD + "?host=db.example.org")),
])
def test_rehearsal_refuses_everything_but_the_disposable_copy(env):
    with pytest.raises(ValueError, match="Only 127.0.0.1"):
        disposable_url(env)


def test_rehearsal_accepts_the_disposable_copy():
    assert disposable_url({"REHEARSAL_DATABASE_URL": GOOD, "DATABASE_URL": "postgresql://elsewhere/x"}) == GOOD


def test_target_check_is_one_select_and_recognises_both_connection_styles():
    sql = re.sub(r"--[^\n]*", "", SQL.read_text(encoding="utf-8"))
    assert sql.count(";") == 1 and sql.strip().startswith("WITH")
    assert not re.search(r"\b(insert|update|delete|drop|alter|create|grant|set)\b", sql, re.I)
    api = "https://abc123.supabase.co"
    assert project_refs("postgresql+psycopg://postgres:p@db.abc123.supabase.co/postgres", api) == ("abc123", "abc123")
    assert project_refs("postgresql+psycopg://postgres.zzz9:p@aws-0.pooler.supabase.com/postgres", api) == ("zzz9", "abc123")
    assert project_refs("sqlite:///x.db", "") == (None, None)
