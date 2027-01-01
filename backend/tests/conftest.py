import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # makes `app` importable without pytest.ini

# Tests must never see real settings: importing app.main would otherwise load the developer's .env.
for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "GEMINI_API_KEY", "SUPABASE_URL",
             "SUPABASE_PUBLISHABLE_KEY", "APP_ENV", "AUTH_MODE", "DATA_MODE"):
    os.environ.pop(name, None)
for name in ("DATABASE_URL", "TEST_POSTGRES_URL"):
    url = urlsplit(os.environ.get(name, ""))
    if url.scheme.startswith("postgres") and (url.hostname not in ("127.0.0.1", "localhost") or url.query):
        pytest.exit(f"{name} is not a local test database. Clear it before running tests.", returncode=2)

from app.config import Settings  # noqa: E402

Settings.model_config["env_file"] = None
