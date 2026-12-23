import os, json
from uuid import uuid4
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.db.models import Base
from app.main import create_app
from app.integrations.demo import DemoServices
from app.schemas.models import Opportunity, Rule, Evidence
from app.agents.graph import build_graph
from app.schemas.models import BusinessProfile, FinanceInput

FIXTURES=Path(__file__).resolve().parents[2]/"data"/"fixtures"
PROFILE=json.loads((FIXTURES/"profile.json").read_text())
SCENARIO=json.loads((FIXTURES/"scenario.json").read_text())

def headers(): return {"X-Viyora-Session": str(uuid4())}

@pytest.fixture
def client(tmp_path):
    app=create_app(Settings(database_url=f"sqlite:///{tmp_path/'test.db'}",data_mode="demo",llm_base_url="",llm_model="",llm_api_key=""))
    Base.metadata.create_all(app.state.engine)
    with TestClient(app) as c: yield c

def make_profile(c, h, **changes):
    r=c.post("/api/v1/profiles",headers=h,json={**PROFILE,**changes})
    assert r.status_code==201,r.text
    return r.json()["profile_id"]

def run(c,h,pid,scenario=None,key=None):
    extra={"Idempotency-Key":key} if key else {}
    r=c.post("/api/v1/assessments",headers={**h,**extra},json={"profile_id":pid,"scenario":scenario})
    assert r.status_code==202,r.text
    rid=r.json()["run_id"]
    r=c.get(f"/api/v1/assessments/{rid}",headers=h)
    assert r.status_code==200,r.text
    return r.json()

def test_health(client):
    assert client.get("/api/v1/health").json()["status"]=="ok"

def test_end_to_end_demo(client):
    h=headers(); pid=make_profile(client,h)
    result=run(client,h,pid,SCENARIO)
    assert result["state"]=="completed"
    assert result["data_mode"]=="demo"
    assert len(result["trace"])==7
    assert len(result["results"])==2
    assert result["results"][0]["status"]=="potentially_ineligible"
    assert result["financial_scenarios"][0]["monthly_payment_lkr"]=="10000.00"
    assert all(o["is_demo"] for o in result["opportunities"])
    opp=client.get("/api/v1/opportunities/demo_loan",params={"run_id":result["run_id"]},headers=h)
    assert opp.status_code==200
    rep=client.get(f'/api/v1/assessments/{result["run_id"]}/report',headers=h)
    assert rep.status_code==200 and "DEMO" in rep.text

def test_unknown_is_not_false(client):
    h=headers(); pid=make_profile(client,h,registered=None,documents=["business_plan"])
    result=run(client,h,pid)
    assert result["results"][0]["status"]=="insufficient_information"
    assert result["results"][0]["checks"][0]["status"]=="unknown"

def test_edit_profile_snapshots(client):
    h=headers(); pid=make_profile(client,h)
    old=run(client,h,pid)
    r=client.patch(f"/api/v1/profiles/{pid}",headers=h,json={"registered":True})
    assert r.status_code==200
    new=run(client,h,pid)
    assert new["results"][0]["status"]=="potentially_eligible"
    prior=client.get(f"/api/v1/assessments/{old['run_id']}",headers=h).json()
    assert prior["results"][0]["status"]=="potentially_ineligible"

def test_owner_isolation(client):
    h=headers(); other=headers(); pid=make_profile(client,h)
    assert client.get(f"/api/v1/profiles/{pid}",headers=other).status_code==404
    result=run(client,h,pid)
    assert client.get(f"/api/v1/assessments/{result['run_id']}",headers=other).status_code==404

def test_input_validation(client):
    h=headers()
    assert client.post("/api/v1/profiles",headers=h,json={**PROFILE,"capital_lkr":-1}).status_code==422
    pid=make_profile(client,h)
    assert client.patch(f"/api/v1/profiles/{pid}",headers=h,json={"idea":None}).status_code==422

def test_idempotent(client):
    h=headers(); pid=make_profile(client,h); key=str(uuid4())
    first=run(client,h,pid,key=key); second=run(client,h,pid,key=key)
    assert first["run_id"]==second["run_id"]
    r=client.post("/api/v1/assessments",headers={**h,"Idempotency-Key":key},json={"profile_id":pid,"scenario":SCENARIO})
    assert r.status_code==409

def test_discovery_failure_no_invented_results():
    class Failed(DemoServices):
        def discover(self,profile,plan):
            raise RuntimeError("failure")
    graph=build_graph(Settings(data_mode="demo",llm_base_url="",llm_model="",llm_api_key=""),Failed())
    profile=BusinessProfile(profile_id=uuid4(),**PROFILE)
    state=graph.invoke({"profile":profile,"scenario":None,"trace":[],"warnings":[],"failures":[]})
    assert state["state"]=="failed"
    assert state["opportunities"]==[] and state["results"]==[]

def test_synthetic_rejected_in_live():
    graph=build_graph(Settings(data_mode="live",llm_base_url="",llm_model="",llm_api_key=""),DemoServices())
    state=graph.invoke({"profile":BusinessProfile(profile_id=uuid4(),**PROFILE),"scenario":None,"warnings":[],"failures":[],"trace":[]})
    assert state["state"]=="partial" and state["opportunities"]==[]

def test_invalid_evidence_rejected():
    opp=DemoServices().discover(BusinessProfile(profile_id=uuid4(),**PROFILE),None)[0]
    raw=opp.model_dump(mode="json")
    raw["rules"][0]["evidence_ids"]=["not_found"]
    with pytest.raises(ValueError):
        Opportunity.model_validate(raw)

@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"),reason="Postgres integration requires TEST_POSTGRES_URL and alembic upgrade head")
def test_postgres_integration():
    app=create_app(Settings(database_url=os.environ["TEST_POSTGRES_URL"],data_mode="demo",llm_base_url="",llm_model="",llm_api_key=""))
    with TestClient(app) as c:
        assert c.get("/api/v1/health").status_code==200
        h=headers(); pid=make_profile(c,h)
        assert run(c,h,pid,SCENARIO)["state"]=="completed"

def test_report_snapshot_finance_and_owner(client):
    h = headers()
    pid = make_profile(client, h, business_name="Snapshot Bakery <tag>")
    result = run(client, h, pid, SCENARIO)
    res = client.patch(f"/api/v1/profiles/{pid}",headers=h,json={"business_name":"Updated Bakery"})
    assert res.status_code == 200

    url = f"/api/v1/assessments/{result['run_id']}/report"
    report = client.get(url, headers=h)
    assert report.status_code == 200
    assert "Snapshot Bakery &lt;tag&gt;" in report.text
    assert "Updated Bakery" not in report.text
    assert "<tag>" not in report.text
    assert "10000.00" in report.text
    assert "25000.00" in report.text
    assert "DEMO" in report.text
    assert "Not assessed" in report.text
    assert client.get(url, headers=headers()).status_code == 404


def test_pdf_report_snapshot_finance_and_owner(client):
    from io import BytesIO
    from pypdf import PdfReader

    h = headers()
    pid = make_profile(client, h, business_name="Snapshot Bakery <tag>")
    result = run(client, h, pid, SCENARIO)
    assert client.patch(
        f"/api/v1/profiles/{pid}", headers=h, json={"business_name": "Updated Bakery"}
    ).status_code == 200

    url = f"/api/v1/assessments/{result['run_id']}/report/pdf"
    report = client.get(url, headers=h)
    assert report.status_code == 200
    assert report.headers["content-type"] == "application/pdf"
    assert report.headers["content-disposition"] == f'attachment; filename="viyora-report-{result["run_id"]}.pdf"'
    assert report.headers["cache-control"] == "no-store"
    assert report.content.startswith(b"%PDF-")
    content = " ".join(
        page.extract_text() for page in PdfReader(BytesIO(report.content)).pages
    )
    assert "Snapshot Bakery <tag>" in content
    assert "Updated Bakery" not in content
    assert "10000.00" in content
    assert "25000.00" in content
    assert "DEMO" in content
    assert "Not assessed" in content
    assert "https://example.invalid/demo_loan" in content
    assert client.get(url, headers=headers()).status_code == 404
    assert client.get(url).status_code == 401
