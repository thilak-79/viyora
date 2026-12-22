from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.db.models import Base
from app.main import create_app


def config(tmp_path, **kwargs):
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'security.db'}", data_mode="demo",
        llm_base_url="", llm_model="", llm_api_key="", app_env="local",
        **kwargs,
    )


def test_supabase_authentication_and_owner_isolation(tmp_path):
    settings = config(
        tmp_path, auth_mode="supabase",
        supabase_url="https://test.supabase.co",
        supabase_publishable_key="sb_publishable_test",
    )
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    user_a, user_b = str(uuid4()), str(uuid4())
    users = {"token-a": user_a, "token-b": user_b}

    def auth_server(url, **kwargs):
        assert url == "https://test.supabase.co/auth/v1/user"
        assert kwargs["headers"]["apikey"] == "sb_publishable_test"
        token = kwargs["headers"]["Authorization"].split(" ", 1)[-1]
        if token not in users:
            return httpx.Response(401)
        return httpx.Response(200, json={"id": users[token]})

    payload = {"sector": "bakery", "idea": "Synthetic business", "business_stage": "idea"}

    with patch("app.security.httpx.get", side_effect=auth_server):
        with TestClient(app) as client:
            # A legacy random session must never bypass real authentication.
            assert client.post("/api/v1/profiles", json=payload,
                headers={"X-Viyora-Session": str(uuid4())}).status_code == 401
            assert client.post("/api/v1/profiles", json=payload,
                headers={"Authorization": "Bearer invalid"}).status_code == 401
            first = client.post("/api/v1/profiles", json=payload,
                headers={"Authorization": "Bearer token-a"})
            assert first.status_code == 201
            path = "/api/v1/profiles/" + first.json()["profile_id"]
            assert client.get(path, headers={"Authorization": "Bearer token-a"}).status_code == 200
            assert client.get(path, headers={"Authorization": "Bearer token-b"}).status_code == 404


def test_auth_server_failure_is_fail_closed(tmp_path):
    app = create_app(config(
        tmp_path, auth_mode="supabase",
        supabase_url="https://test.supabase.co",
        supabase_publishable_key="sb_publishable_test",
    ))
    Base.metadata.create_all(app.state.engine)
    with patch("app.security.httpx.get", side_effect=httpx.ReadTimeout("offline")):
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/profiles/" + str(uuid4()),
                headers={"Authorization": "Bearer test"},
            )
            assert response.status_code == 503


def test_assessment_rate_limit(tmp_path):
    app = create_app(config(tmp_path, auth_mode="session", assessment_rate_per_minute=1))
    Base.metadata.create_all(app.state.engine)
    with TestClient(app) as client:
        headers = {"X-Viyora-Session": str(uuid4())}
        profile = client.post("/api/v1/profiles", headers=headers, json={
            "sector":"bakery", "idea":"Synthetic", "business_stage":"idea",
        })
        body = {"profile_id": profile.json()["profile_id"]}
        assert client.post("/api/v1/assessments", json=body, headers=headers).status_code == 202
        second = client.post("/api/v1/assessments", json=body, headers=headers)
        assert second.status_code == 429
        assert int(second.headers["Retry-After"]) > 0


def test_deployment_rejects_legacy_auth():
    with pytest.raises(ValidationError):
        Settings(app_env="deployment", auth_mode="session")


def test_deployment_rejects_unverified_database_tls():
    with pytest.raises(ValidationError):
        Settings(
            app_env="deployment", auth_mode="supabase",
            supabase_url="https://test.supabase.co",
            supabase_publishable_key="sb_publishable_test",
            database_url="postgresql+psycopg://user:pass@host/db?sslmode=require",
            cors_origins="https://example.invalid",
        )


def test_deployment_rejects_insecure_cors():
    with pytest.raises(ValidationError):
        Settings(
            app_env="deployment", auth_mode="supabase",
            supabase_url="https://test.supabase.co",
            supabase_publishable_key="sb_publishable_test",
            database_url="postgresql+psycopg://user:pass@host/db?sslmode=verify-full&sslrootcert=/etc/secrets/ca.crt",
            cors_origins="*",
        )
