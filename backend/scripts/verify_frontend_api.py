"""HTTP contract smoke test for the local Viyora React integration.

Run from backend: python -m scripts.verify_frontend_api
This script creates only synthetic test records in the running test backend.
It cannot verify React rendering or a real browser's behavior.
"""
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx

API = "http://127.0.0.1:8000/api/v1"
ORIGIN = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5173"
if ORIGIN not in {"http://localhost:5173", "http://127.0.0.1:5173"}:
    raise SystemExit("Use the local frontend origin on port 5173.")

FIXTURES = Path(__file__).resolve().parents[2] / "data" / "fixtures"
profile = json.loads((FIXTURES / "profile.json").read_text(encoding="utf-8"))
scenario = json.loads((FIXTURES / "scenario.json").read_text(encoding="utf-8"))
session = str(uuid4())
other_session = str(uuid4())
idem_key = str(uuid4())


def expect(response, status, check):
    if response.status_code != status:
        raise AssertionError(f"{check}: expected {status}, got {response.status_code}")
    return response


def passed(check):
    print(f"PASS: {check}", flush=True)


with httpx.Client(base_url=API + "/", timeout=90, trust_env=False) as client:
    health = expect(client.get("health"), 200, "Health").json()
    assert health["database"] == "ready" and health["data_mode"] == "demo"
    passed("Demo backend health")

    preflight = expect(
        client.options("profiles", headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers":
                "content-type,x-viyora-session,idempotency-key,authorization",
        }), 200, "CORS preflight"
    )
    assert preflight.headers.get("Access-Control-Allow-Origin") == ORIGIN
    allowed = preflight.headers.get("Access-Control-Allow-Headers", "").lower()
    assert all(h in allowed for h in (
        "x-viyora-session", "idempotency-key", "authorization", "content-type"
    ))
    passed("Allowed frontend origin and CORS headers")

    headers = {"X-Viyora-Session": session, "Origin": ORIGIN}
    outsider = {"X-Viyora-Session": other_session, "Origin": ORIGIN}
    r = expect(client.post("profiles", json=profile, headers=headers), 201, "Create profile")
    pid = r.json()["profile_id"]
    assert r.headers.get("Access-Control-Allow-Origin") == ORIGIN
    assert r.headers.get("X-Request-ID")
    passed("Create profile and response request ID")

    owned = expect(client.get(f"profiles/{pid}", headers=headers), 200, "Retrieve own profile").json()
    assert owned["profile_id"] == pid
    expect(client.get(f"profiles/{pid}", headers=outsider), 404, "Other session")
    expect(client.get(f"profiles/{pid}"), 401, "Missing session")
    passed("Session persistence, isolation and missing-auth rejection")

    edited = expect(client.patch(f"profiles/{pid}", headers=headers,
                                json={"registered": True}), 200, "Edit profile").json()
    assert edited["registered"] is True
    expect(client.patch(f"profiles/{pid}", headers=headers,
                        json={"idea": None}), 422, "Invalid profile edit")
    passed("Profile editing and validation")

    body = {"profile_id": pid, "scenario": scenario}
    run_headers = {**headers, "Idempotency-Key": idem_key}
    created = expect(client.post("assessments", headers=run_headers, json=body),
                     202, "Start assessment").json()
    rid = created["run_id"]
    repeated = expect(client.post("assessments", headers=run_headers, json=body),
                      202, "Repeat assessment").json()
    assert repeated["run_id"] == rid
    passed("Asynchronous assessment creation and idempotency")

    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        result = expect(client.get(f"assessments/{rid}", headers=headers),
                        200, "Poll assessment").json()
        if result["state"] not in {"queued", "running"}:
            break
        time.sleep(1)
    else:
        raise AssertionError("Assessment polling timed out")

    assert result["state"] == "completed", result["state"]
    assert result["data_mode"] == "demo"
    assert result["opportunities"] and all(o["is_demo"] for o in result["opportunities"])
    assert result["results"] and result["financial_scenarios"]
    assert result["financial_scenarios"][0]["monthly_payment_lkr"] == "10000.00"
    assert all(key in result for key in (
        "readiness", "competitors", "warnings", "node_timings_ms", "workflow_duration_ms"
    ))
    assert "business_context" in result["trace"]
    passed("Completed demo assessment and frontend response fields")

    opportunity = result["opportunities"][0]["opportunity_id"]
    detail = expect(client.get(f"opportunities/{opportunity}", headers=headers,
                               params={"run_id": rid}), 200, "Opportunity details").json()
    assert detail["opportunity_id"] == opportunity
    expect(client.get(f"assessments/{rid}", headers=outsider), 404, "Other session assessment")
    passed("Opportunity details and assessment isolation")

    report = expect(client.get(f"assessments/{rid}/report", headers=headers),
                    200, "Report export")
    assert "text/html" in report.headers["Content-Type"].lower()
    assert "DEMO" in report.text
    expect(client.get(f"assessments/{rid}/report", headers=outsider), 404, "Other session report")
    Path("assessment_demo.html").write_text(report.text, encoding="utf-8")
    passed("Authenticated HTML report export")

print("PASS: Local frontend HTTP API contract (9 checks).")
print("React rendering and real browser authentication require separate UI testing.")
