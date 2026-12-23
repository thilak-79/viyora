
"""Integration tests for Viyora Module 4."""

import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.models import Base
from app.main import create_app

from app.integrations.demo import DemoServices
from app.integrations.live import LiveServices

from app.financial_engine import service as finance_service


class Module4Services(DemoServices):
    """Synthetic discovery with real Module 4 calculations."""

    def evaluate(self, profile, opportunity):
        return LiveServices().evaluate(profile, opportunity)

    def calculate(self, scenario):
        return LiveServices().calculate(scenario)


@pytest.fixture
def client(tmp_path):

    settings = Settings(
        _env_file=None,
        database_url=(
            f"sqlite:///{tmp_path / 'module4.db'}"
        ),
        data_mode="demo",
        app_env="local",
        auth_mode="session",
        llm_base_url="",
        llm_api_key="",
        llm_model="",
    )

    app = create_app(
        settings,
        services=Module4Services(),
    )

    Base.metadata.create_all(app.state.engine)

    with TestClient(app) as test_client:
        yield test_client


def run_assessment(
    client,
    registered,
    documents,
    scenario=None,
):

    headers = {
        "X-Viyora-Session": str(uuid4())
    }

    profile = {
        "business_name": "Synthetic Bakery",
        "sector": "bakery",
        "idea": "Production of bakery products",
        "district": "Kandy",
        "business_stage": "operating",
        "registered": registered,
        "documents": documents,
        "capital_lkr": 500000,
        "years_operating": 3,
    }

    response = client.post(
        "/api/v1/profiles",
        headers=headers,
        json=profile,
    )

    assert response.status_code == 201, response.text

    profile_id = response.json()["profile_id"]

    response = client.post(
        "/api/v1/assessments",
        headers=headers,
        json={
            "profile_id": profile_id,
            "scenario": scenario,
        },
    )

    assert response.status_code == 202, response.text

    run_id = response.json()["run_id"]

    deadline = time.monotonic() + 10

    while time.monotonic() < deadline:

        response = client.get(
            f"/api/v1/assessments/{run_id}",
            headers=headers,
        )

        assert response.status_code == 200

        result = response.json()

        if result["state"] in {
            "completed",
            "partial",
            "failed",
        }:
            return result

        time.sleep(0.1)

    pytest.fail("Assessment did not finish within 10 seconds")


@pytest.mark.parametrize(
    "registered,documents,expected_loan,expected_tender",
    [
        (
            True,
            ["business_plan"],
            "potentially_eligible",
            "potentially_ineligible",
        ),
        (
            False,
            ["business_plan"],
            "potentially_ineligible",
            "potentially_ineligible",
        ),
        (
            None,
            None,
            "insufficient_information",
            "insufficient_information",
        ),
    ],
)
def test_module4_eligibility_api(
    client,
    registered,
    documents,
    expected_loan,
    expected_tender,
):

    result = run_assessment(
        client,
        registered,
        documents,
    )

    assert result["state"] == "completed"
    assert result["data_mode"] == "demo"

    results = {
        item["opportunity_id"]: item
        for item in result["results"]
    }

    assert results["demo_loan"]["status"] == expected_loan

    assert (
        results["demo_tender"]["status"]
        == expected_tender
    )

    assert "supplier_registration" in (
        results["demo_tender"]["missing_documents"]
    )

    assert all(
        opportunity["is_demo"]
        for opportunity in result["opportunities"]
    )


def test_module4_finance_api(client):

    scenario = {
        "principal_lkr": 1000000,
        "annual_interest_rate_pct": 12,
        "months": 36,
        "monthly_revenue_lkr": 250000,
        "monthly_cost_lkr": 170000,
    }

    result = run_assessment(
        client,
        True,
        ["business_plan"],
        scenario,
    )

    assert result["state"] == "completed"

    finance = result["financial_scenarios"][0]

    assert finance["monthly_payment_lkr"] == "33214.31"

    assert finance["total_interest_lkr"] == "195715.15"

    assert (
        finance["monthly_cash_flow_after_payment_lkr"]
        == "46785.69"
    )

    assert finance["assumptions"] == scenario

    assert "financial_scenario" in result["trace"]


def test_module4_finance_failure(
    client,
    monkeypatch,
):

    def broken_calculator(scenario):
        raise RuntimeError("Simulated calculator failure")

    monkeypatch.setattr(
        finance_service,
        "calculate",
        broken_calculator,
    )

    result = run_assessment(
        client,
        True,
        ["business_plan"],
        {
            "principal_lkr": 120000,
            "annual_interest_rate_pct": 0,
            "months": 12,
        },
    )

    assert result["state"] == "partial"

    assert result["financial_scenarios"] == []

    assert result["results"]

    assert any(
        "Financial scenario unavailable" in warning
        for warning in result["warnings"]
    )
