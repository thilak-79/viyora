"""Advanced inputs, results and reports remain tied to the owned assessment."""
from copy import deepcopy
from io import BytesIO

from pypdf import PdfReader

from app.db.models import RunRow
from test_advanced_finance_api import client, headers, EXAMPLE


def create_profile(client, owner):
    response = client.post("/api/v1/profiles", headers=owner, json={
        "business_name": "Snapshot Bakery", "sector": "Bakery", "district": "Kandy",
        "business_stage": "idea", "registered": False, "idea": "Produce bread.",
        "documents": ["business_plan"],
    })
    assert response.status_code == 201, response.text
    return response.json()["profile_id"]


def start(client, owner, body):
    response = client.post("/api/v1/assessments", headers=owner, json=body)
    assert response.status_code == 202, response.text
    return "/api/v1/assessments/" + response.json()["run_id"]


def test_saved_advanced_report_and_isolation(client):
    owner = headers()
    owner["Idempotency-Key"] = "advanced-report"
    profile_id = create_profile(client, owner)
    request = {"profile_id": profile_id, "scenario": EXAMPLE["scenario"],
               "advanced_finance": EXAMPLE}
    url = start(client, owner, request)
    saved = client.get(url, headers=owner)
    assert saved.status_code == 200 and saved.json()["state"] == "completed"
    assert "advanced_finance" not in saved.json()
    assert start(client, owner, request) == url
    different = deepcopy(request)
    different["advanced_finance"]["existing_debt_payment_lkr"] = 0
    assert client.post("/api/v1/assessments", headers=owner, json=different).status_code == 409

    # A later edit of the profile cannot change the saved report.
    assert client.patch(f"/api/v1/profiles/{profile_id}", headers=owner,
                        json={"business_name": "Edited Bakery"}).status_code == 200
    html = client.get(url + "/report", headers=owner)
    pdf = client.get(url + "/report/pdf", headers=owner)
    assert html.status_code == pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")
    assert pdf.headers["content-disposition"].startswith("attachment;")
    pdf_text = " ".join(page.extract_text() for page in PdfReader(BytesIO(pdf.content)).pages)
    for report in (html.text, pdf_text):
        for expected in ("Snapshot Bakery", "Saved advanced financial analysis",
                         "Opportunity ranking at assessment time", "Rank 1:",
                         "Rank 2:", "500", "20000.00", "2.33",
                         "185000.00", "420000.00", "DEMO"):
            assert expected in report
        assert "Edited Bakery" not in report
    assert client.get(url + "/report", headers=headers()).status_code == 404
    assert client.get(url + "/report/pdf", headers=headers()).status_code == 404
    with client.app.state.session_factory() as db:
        row = db.get(RunRow, url.rsplit("/", 1)[-1])
        assert row.result["advanced_finance"]["assumptions"]["existing_debt_payment_lkr"] == 5000


def test_mismatched_scenario_rejected(client):
    owner = headers()
    profile_id = create_profile(client, owner)
    request = {"profile_id": profile_id, "advanced_finance": EXAMPLE}
    assert client.post("/api/v1/assessments", json=request, headers=owner).status_code == 422
    request["scenario"] = {**EXAMPLE["scenario"], "months": 24}
    assert client.post("/api/v1/assessments", json=request, headers=owner).status_code == 422


def test_existing_basic_report_still_works(client):
    owner = headers()
    profile_id = create_profile(client, owner)
    url = start(client, owner, {"profile_id": profile_id, "scenario": EXAMPLE["scenario"]})
    response = client.get(url + "/report", headers=owner)
    assert response.status_code == 200
    assert "No advanced financial analysis saved" in response.text
    assert client.get(url + "/report/pdf", headers=owner).status_code == 200


def test_unknown_and_long_projection(client):
    owner = headers()
    profile_id = create_profile(client, owner)
    inputs = deepcopy(EXAMPLE)
    inputs["projection"]["months"] = 120
    inputs["capital"] = None
    url = start(client, owner, {"profile_id": profile_id, "scenario": inputs["scenario"],
                                "advanced_finance": inputs})
    pdf = client.get(url + "/report/pdf", headers=owner)
    assert pdf.status_code == 200
    report = " ".join(p.extract_text() for p in PdfReader(BytesIO(pdf.content)).pages)
    assert "Month 120" in report and "Not requested." in report


def test_inconsistent_saved_data_rejected(client):
    owner = headers()
    profile_id = create_profile(client, owner)
    url = start(client, owner, {"profile_id": profile_id, "scenario": EXAMPLE["scenario"],
                                "advanced_finance": EXAMPLE})
    with client.app.state.session_factory() as db:
        row = db.get(RunRow, url.rsplit("/", 1)[-1])
        corrupt = deepcopy(row.result)
        corrupt["advanced_finance"]["assumptions"]["scenario"]["months"] = 24
        row.result = corrupt
        db.commit()
    for path in ("/report", "/report/pdf"):
        assert client.get(url + path, headers=owner).status_code == 409
