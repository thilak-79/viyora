import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.models import Base
from app.main import create_app

from app.integrations.demo import DemoServices
from app.integrations.live import LiveServices

from app.business_intel import service


FIXTURES = Path(__file__).resolve().parents[2] / "data" / "fixtures"

PROFILE = json.loads(
    (FIXTURES / "profile.json").read_text(encoding="utf-8")
)

SCENARIO = json.loads(
    (FIXTURES / "scenario.json").read_text(encoding="utf-8")
)

PROFILE.update({
    "sector": "bakery",
    "district": "Kandy",
    "registered": False
})


class Module5Services(DemoServices):

    def enrich(self, profile):
        return LiveServices().enrich(profile)


def configure_module5(monkeypatch, tmp_path, fetch):

    actual_enrich = service.enrich

    def controlled_enrich(profile):
        return actual_enrich(
            profile,
            fetch=fetch,
            snapshot_dir=tmp_path
        )

    monkeypatch.setattr(
        service,
        "enrich",
        controlled_enrich
    )

    return Module5Services()


def run_assessment(tmp_path, services=None):

    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'integration.db'}",
        data_mode="demo",
        auth_mode="session",
        app_env="local",
        llm_base_url="",
        llm_model="",
        llm_api_key=""
    )

    app = create_app(
        settings,
        services=services
    )

    Base.metadata.create_all(app.state.engine)

    headers = {
        "X-Viyora-Session": str(uuid4())
    }

    with TestClient(app) as client:

        response = client.post(
            "/api/v1/profiles",
            headers=headers,
            json=PROFILE
        )

        assert response.status_code == 201, response.text

        profile_id = response.json()["profile_id"]

        response = client.post(
            "/api/v1/assessments",
            headers=headers,
            json={
                "profile_id": profile_id,
                "scenario": SCENARIO
            }
        )

        assert response.status_code == 202, response.text

        run_id = response.json()["run_id"]

        response = client.get(
            f"/api/v1/assessments/{run_id}",
            headers=headers
        )

        assert response.status_code == 200, response.text

        return response.json()


def fake_fetch(lat, lon, radius, tags):

    return [
        {
            "lat": 7.2950,
            "lon": 80.6400,
            "tags": {
                "name": "SYNTHETIC: Bakery B"
            }
        },
        {
            "lat": 7.2910,
            "lon": 80.6340,
            "tags": {
                "name": "SYNTHETIC: Bakery A"
            }
        }
    ]


def unavailable_fetch(*args):
    raise TimeoutError("Simulated OpenStreetMap outage")


def test_real_module5_success(monkeypatch, tmp_path):

    services = configure_module5(
        monkeypatch,
        tmp_path,
        fake_fetch
    )

    result = run_assessment(tmp_path, services)

    assert result["state"] == "completed"
    assert result["data_mode"] == "demo"

    assert len(result["competitors"]) == 2

    assert result["competitors"][0]["name"] == (
        "SYNTHETIC: Bakery A"
    )

    assert result["readiness"]

    assert all(
        step["state"] in {"missing", "needs_review"}
        for step in result["readiness"]
    )

    assert any(
        "Indicative only" in warning
        for warning in result["warnings"]
    )

    assert "business_context" in result["trace"]
    assert "enrich" in result["node_timings_ms"]

    assert result["financial_scenarios"]
    assert result["opportunities"]

    assert all(
        opportunity["is_demo"]
        for opportunity in result["opportunities"]
    )


def test_real_module5_network_unavailable(
    monkeypatch,
    tmp_path
):

    services = configure_module5(
        monkeypatch,
        tmp_path,
        unavailable_fetch
    )

    result = run_assessment(tmp_path, services)

    assert result["state"] == "completed"

    assert result["competitors"] == []

    assert any(
        "temporarily unavailable" in warning.lower()
        for warning in result["warnings"]
    )

    assert result["readiness"]
    assert result["financial_scenarios"]
    assert result["opportunities"]


def test_real_module5_snapshot_fallback(
    monkeypatch,
    tmp_path
):

    snapshot = tmp_path / "osm_kandy_bakery.csv"

    snapshot.write_text(
        "name,category,lat,lon,osm_id,retrieved_at,source_url\n"
        "SYNTHETIC Cached Bakery,bakery,7.291,80.634,"
        "1,2026-12-22,https://example.invalid/test\n",
        encoding="utf-8"
    )

    services = configure_module5(
        monkeypatch,
        tmp_path,
        unavailable_fetch
    )

    result = run_assessment(tmp_path, services)

    assert result["state"] == "completed"

    assert len(result["competitors"]) == 1

    assert result["competitors"][0]["name"] == (
        "SYNTHETIC Cached Bakery"
    )

    assert result["competitors"][0][
        "retrieved_at"
    ].startswith("2026-12-22")

    assert any(
        "cached" in warning.lower()
        for warning in result["warnings"]
    )


@pytest.mark.parametrize(
    "failure",
    ["exception", "invalid_schema"]
)
def test_module5_unhandled_failure(
    monkeypatch,
    tmp_path,
    failure
):

    def broken_enrich(profile):

        if failure == "exception":
            raise RuntimeError(
                "Simulated module failure"
            )

        return {
            "competitors": [
                {
                    "name": "Invalid",
                    "lat": 999
                }
            ]
        }

    monkeypatch.setattr(
        service,
        "enrich",
        broken_enrich
    )

    result = run_assessment(
        tmp_path,
        Module5Services()
    )

    assert result["state"] == "partial"

    assert result["competitors"] == []
    assert result["readiness"] == []

    assert any(
        "business readiness" in warning.lower()
        for warning in result["warnings"]
    )

    assert result["financial_scenarios"]
    assert result["opportunities"]


def test_default_demo_remains_isolated(
    monkeypatch,
    tmp_path
):

    def unexpected_call(profile):
        pytest.fail(
            "Demo mode must not invoke live Module 5"
        )

    monkeypatch.setattr(
        service,
        "enrich",
        unexpected_call
    )

    result = run_assessment(tmp_path)

    assert result["state"] == "completed"
    assert result["data_mode"] == "demo"

    assert result["competitors"] == []
    assert result["readiness"] == []