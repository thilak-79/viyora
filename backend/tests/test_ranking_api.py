"""End-to-end/API boundary tests for authenticated assessment ranking."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.models import Base, RunRow
from app.main import create_app

PROFILE = {
    "business_name": "Zyntrix Bakery",
    "sector": "Bakery",
    "district": "Kandy",
    "idea": "A small bakery producing bread, cakes and pastries.",
    "business_stage": "idea",
    "registered": False,
    "documents": ["business_plan"],
}


def headers():
    return {"X-Viyora-Session": str(uuid4())}


@pytest.fixture
def client(tmp_path):
    app = create_app(Settings(
        database_url=f"sqlite:///{tmp_path / 'rank.db'}",
        auth_mode="session",
        data_mode="demo",
        llm_base_url="",
        llm_model="",
        llm_api_key="",
    ))
    Base.metadata.create_all(app.state.engine)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def assessment(client):
    owner = headers()
    profile = client.post("/api/v1/profiles", headers=owner, json=PROFILE)
    assert profile.status_code == 201, profile.text
    started = client.post("/api/v1/assessments", headers=owner, json={
        "profile_id": profile.json()["profile_id"],
    })
    assert started.status_code == 202, started.text
    run_id = started.json()["run_id"]
    saved = client.get(f"/api/v1/assessments/{run_id}", headers=owner)
    assert saved.status_code == 200, saved.text
    assert saved.json()["state"] == "completed"
    return owner, run_id


def ranking_url(run_id):
    return f"/api/v1/assessments/{run_id}/ranking"


def modify_run(client, run_id, change):
    with client.app.state.session_factory() as db:
        row = db.get(RunRow, run_id)
        assert row is not None
        change(row)
        db.commit()


def test_demo_ranking_from_saved_assessment(client, assessment):
    owner, run_id = assessment
    res = client.get(ranking_url(run_id), headers=owner)
    assert res.status_code == 200, res.text
    assert res.headers["cache-control"] == "no-store"
    data = res.json()
    assert data["run_id"] == run_id
    assert data["state"] == "completed"
    assert data["data_mode"] == "demo"
    assert data["preferred_type"] is None
    assert data["excluded_opportunities"] == []
    assert any("DEMO MODE" in warning for warning in data["warnings"])
    assert any("availability is unknown" in warning for warning in data["warnings"])
    assert datetime.fromisoformat(data["as_of"].replace("Z", "+00:00")).utcoffset() is not None
    loan, tender = data["ranked_opportunities"]
    assert (loan["rank"], loan["opportunity_id"]) == (1, "demo_loan")
    assert (tender["rank"], tender["opportunity_id"]) == (2, "demo_tender")
    assert loan["mandatory_passed"] == 1 and loan["mandatory_total"] == 2
    assert tender["mandatory_passed"] == 0 and tender["mandatory_total"] == 2
    assert loan["eligibility_status"] == "potentially_ineligible"
    assert tender["eligibility_status"] == "potentially_ineligible"
    assert loan["preferred_type_match"] is None
    assert "business_registration" in loan["missing_documents"]
    assert loan["reasons"]


def test_preferred_type_is_applied_by_module4(client, assessment):
    owner, run_id = assessment
    res = client.get(ranking_url(run_id), headers=owner, params={"preferred_type": "tender"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["preferred_type"] == "tender"
    assert [item["opportunity_id"] for item in data["ranked_opportunities"]] == [
        "demo_tender", "demo_loan",
    ]
    assert data["ranked_opportunities"][0]["preferred_type_match"] is True
    assert data["ranked_opportunities"][1]["preferred_type_match"] is False


def test_owner_isolation_and_missing_auth(client, assessment):
    owner, run_id = assessment
    assert client.get(ranking_url(run_id)).status_code == 401
    assert client.get(ranking_url(run_id), headers=headers()).status_code == 404
    assert client.get(ranking_url(uuid4()), headers=owner).status_code == 404


def test_invalid_preference(client, assessment):
    owner, run_id = assessment
    assert client.get(ranking_url(run_id), headers=owner,
                      params={"preferred_type": "grant"}).status_code == 422


@pytest.mark.parametrize("state", ["queued", "running", "failed"])
def test_unfinished_or_failed_run_not_ranked(client, assessment, state):
    owner, run_id = assessment
    modify_run(client, run_id, lambda row: setattr(row, "state", state))
    assert client.get(ranking_url(run_id), headers=owner).status_code == 409


def test_partial_consistent_assessment_is_explicit(client, assessment):
    owner, run_id = assessment
    modify_run(client, run_id, lambda row: setattr(row, "state", "partial"))
    res = client.get(ranking_url(run_id), headers=owner)
    assert res.status_code == 200
    data = res.json()
    assert data["state"] == "partial"
    assert any("Partial assessment" in warning for warning in data["warnings"])
    assert len(data["ranked_opportunities"]) == 2


@pytest.mark.parametrize("issue", ["missing_check", "missing_result", "wrong_status"])
def test_inconsistent_saved_results_not_ranked(client, assessment, issue):
    owner, run_id = assessment

    def invalidate(row):
        import copy
        payload = copy.deepcopy(row.result)
        if issue == "missing_check":
            payload["results"][0]["checks"].pop()
        elif issue == "missing_result":
            payload["results"].pop()
        else:
            payload["results"][0]["status"] = "potentially_eligible"
        row.result = payload
        row.state = "partial"

    modify_run(client, run_id, invalidate)
    res = client.get(ranking_url(run_id), headers=owner)
    assert res.status_code == 409
    assert "incomplete or inconsistent" in res.json()["detail"]


def test_closed_and_expired_entries_excluded(client, assessment):
    owner, run_id = assessment

    def close_and_expire(row):
        import copy
        payload = copy.deepcopy(row.result)
        payload["opportunities"][0]["state"] = "closed"
        payload["results"][0]["status"] = "closed"
        payload["results"][0]["checks"] = []
        payload["opportunities"][1]["deadline_at"] = (
            datetime.now(timezone.utc) - timedelta(days=1)
        ).isoformat()
        row.result = payload

    modify_run(client, run_id, close_and_expire)
    res = client.get(ranking_url(run_id), headers=owner)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["ranked_opportunities"] == []
    assert data["excluded_opportunities"] == [
        {"opportunity_id": "demo_loan", "reason": "closed"},
        {"opportunity_id": "demo_tender", "reason": "expired"},
    ]
    assert any("No rankable entries" in warning for warning in data["warnings"])


def test_ranking_does_not_change_original_assessment(client, assessment):
    owner, run_id = assessment
    path = f"/api/v1/assessments/{run_id}"
    before = client.get(path, headers=owner).json()
    assert client.get(ranking_url(run_id), headers=owner).status_code == 200
    after = client.get(path, headers=owner).json()
    assert before == after
