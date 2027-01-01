"""Operator check: which database does the backend really use? Read-only, prints no password.

Run from backend/:   python -m scripts.readonly_target_check
Uses DATABASE_URL and SUPABASE_URL from your own settings. Compare the output with the same
SQL file pasted into the Supabase SQL Editor.
"""
import re
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.config import Settings
from app.db.session import make_engine

SQL = Path(__file__).with_suffix(".sql")


def project_refs(database_url, supabase_url):
    """Project reference in each URL (it is a public identifier), or None when absent."""
    url = make_url(database_url)
    direct = re.fullmatch(r"db\.([a-z0-9]+)\.supabase\.co", url.host or "")
    pooled = re.fullmatch(r"[^.]+\.([a-z0-9]+)", url.username or "")
    api = re.fullmatch(r"([a-z0-9]+)\.supabase\.co", urlsplit(supabase_url).hostname or "")
    database = direct or pooled
    return database.group(1) if database else None, api.group(1) if api else None


def main():
    engine = None
    try:
        settings = Settings()
        database, api = project_refs(settings.database_url, settings.supabase_url)
        same = "MATCH" if database and database == api else "DIFFERENT or not recognised: stop and check"
        print(f"Project in DATABASE_URL: {database}\nProject in SUPABASE_URL: {api}\nResult: {same}\n")
        engine = make_engine(settings)
        if engine.dialect.name != "postgresql":
            raise RuntimeError("DATABASE_URL is not PostgreSQL")
        with engine.connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            for item, value in conn.execute(text(SQL.read_text(encoding="utf-8").replace("::", r"\:\:"))).all():
                print(f"{item}: {value}")
            conn.rollback()
        return 0
    except Exception as exc:
        # Driver messages can contain the host and user name.
        print(f"FAIL: target check ({type(exc).__name__}). Check the network, password and CA path.")
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
