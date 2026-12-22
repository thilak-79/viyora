"""Run against an already-started backend. Uses only synthetic test inputs."""
import sys,time,json
from pathlib import Path
from uuid import uuid4
import httpx
base=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8000"
fixtures=Path(__file__).resolve().parents[2]/"data"/"fixtures"
headers={"X-Viyora-Session":str(uuid4())}
with httpx.Client(base_url=base,headers=headers,timeout=90,trust_env=False) as client:
    r=client.get("/api/v1/health"); r.raise_for_status(); print("HEALTH",r.json())
    r=client.post("/api/v1/profiles",json=json.loads((fixtures/"profile.json").read_text()))
    r.raise_for_status(); pid=r.json()["profile_id"]; print("PROFILE",pid)
    r=client.post("/api/v1/assessments",headers={"Idempotency-Key":str(uuid4())},
                  json={"profile_id":pid,"scenario":json.loads((fixtures/"scenario.json").read_text())})
    r.raise_for_status(); rid=r.json()["run_id"]
    for _ in range(45):
        r=client.get(f"/api/v1/assessments/{rid}"); r.raise_for_status(); result=r.json()
        if result["state"] in ("completed","partial","failed"): break
        time.sleep(1)
    print(json.dumps(result,indent=2))
    assert result["state"] in ("completed","partial"), result["state"]
    if result["data_mode"]=="demo":
        assert result["state"]=="completed"
        assert result["results"][0]["status"]=="potentially_ineligible"
        assert result["financial_scenarios"][0]["monthly_payment_lkr"]=="10000.00"
        assert all(x["is_demo"] for x in result["opportunities"])
    r=client.get(f"/api/v1/assessments/{rid}/report"); r.raise_for_status()
    Path("assessment_demo.html").write_text(r.text,encoding="utf-8")
    print("PASS. Open assessment_demo.html in your browser.")
