from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr, Field, model_validator
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", hide_input_in_errors=True)
    database_url: str = "sqlite:///./viyora.db"
    data_mode: Literal["demo", "live"] = "demo"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    gemini_api_key: SecretStr = SecretStr("")
    rag_opportunity_map: str = ""
    embedding_model: str = Field(default="gemini-embedding-001", min_length=1, max_length=200)
    embedding_dimension: int = Field(default=768, ge=768, le=768)
    llm_timeout_seconds: float = Field(default=12, gt=0, le=60)
    discovery_max_attempts: int = Field(default=2, ge=1, le=2)
    app_env: Literal["local", "deployment"] = "local"
    auth_mode: Literal["session", "supabase"] = "session"
    supabase_url: str = ""
    supabase_publishable_key: SecretStr = SecretStr("")
    auth_timeout_seconds: float = Field(default=10, gt=0, le=30)
    assessment_rate_per_minute: int = Field(default=10, ge=1, le=100)

    @model_validator(mode="after")
    def validate_security(self):
        if self.auth_mode == "supabase":
            url = urlsplit(self.supabase_url)
            if (
                url.scheme != "https"
                or not (url.hostname or "").endswith(".supabase.co")
                or url.path not in ("", "/")
                or url.query or url.fragment or url.username or url.password
                or url.port not in (None, 443)
            ):
                raise ValueError("Use the project HTTPS Supabase URL")
            if not self.supabase_publishable_key.get_secret_value().startswith("sb_publishable_"):
                raise ValueError("A Supabase publishable key is required")

        if self.app_env == "deployment":
            if self.auth_mode != "supabase":
                raise ValueError("Deployment requires Supabase authentication")
            try:
                url = make_url(self.database_url)
            except Exception:
                raise ValueError("Invalid deployment database URL") from None
            if (
                url.drivername != "postgresql+psycopg"
                or url.query.get("sslmode") != "verify-full"
                or not url.query.get("sslrootcert")
            ):
                raise ValueError("Deployment requires PostgreSQL with verified TLS and a CA path")
            if not self.origins:
                raise ValueError("Deployment requires explicit frontend origins")
            for origin in self.origins:
                parsed = urlsplit(origin)
                if (
                    parsed.scheme != "https" or not parsed.hostname
                    or "*" in origin or parsed.path or parsed.query or parsed.fragment
                    or parsed.username or parsed.password
                ):
                    raise ValueError("Deployment requires exact HTTPS frontend origins")
        return self

    @property
    def origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]
    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url and self.llm_model and self.llm_api_key.get_secret_value())
