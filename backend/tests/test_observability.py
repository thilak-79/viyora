from uuid import uuid4, UUID

from fastapi.testclient import TestClient
from app.config import Settings
from app.db.models import Base
from app.main import create_app


def test_request_id_and_persisted_workflow_timings(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'timings.db'}",
        data_mode="demo", llm_base_url="", llm_model="", llm_api_key="",
    )
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)

    with TestClient(app) as client:
        live = client.get("/api/v1/live")
        assert live.status_code == 200
        assert UUID(live.headers["X-Request-ID"])
        headers = {"X-Viyora-Session": str(uuid4())}
        profile = client.post("/api/v1/profiles", headers=headers, json={
            "sector": "bakery", "idea": "Synthetic bakery", "business_stage": "idea",
            "registered": False, "documents": ["business_plan"],
        })
        assert profile.status_code == 201
        run = client.post("/api/v1/assessments", headers=headers, json={
            "profile_id": profile.json()["profile_id"]
        })
        assert run.status_code == 202
        final = client.get("/api/v1/assessments/" + run.json()["run_id"], headers=headers)
        assert final.status_code == 200
        result = final.json()
        assert result["state"] == "completed"
        assert result["workflow_duration_ms"] >= 0
        assert set(result["node_timings_ms"]) == {
            "plan", "discover", "evidence_gate", "assess", "finance", "enrich", "compose"
        }
        assert all(ms >= 0 for ms in result["node_timings_ms"].values())
