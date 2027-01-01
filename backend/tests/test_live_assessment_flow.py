"""One Kandy bakery profile through the real API, LangGraph and all four live adapters.

Only the network is replaced: Gemini chat, Gemini embeddings, OpenStreetMap and Supabase Auth.
Everything else is the shipped code on an isolated SQLite file. All documents are SYNTHETIC;
only the source IDs come from the reviewed grouping manifest. This does not prove that real
providers, real documents or PostgreSQL search work.
"""
import io
import json
import re
import socket
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents import graph as graph_module
from app.api import routes
from app.business_intel import enrich as osm
from app.config import Settings
from app.db import repository
from app.db.models import Base, RunRow, chunks, sources
from app.eligibility import service as eligibility
from app.main import create_app
from app.rag import service as rag

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2027, 1, 15, 6, 0, tzinfo=timezone.utc)
OWNER, STRANGER = "owner-token", "stranger-token"
USERS = {OWNER: str(uuid4()), STRANGER: str(uuid4())}
SCENARIO = json.loads((ROOT / "data/fixtures/scenario.json").read_text(encoding="utf-8"))
BAKERY = {**json.loads((ROOT / "data/fixtures/profile.json").read_text(encoding="utf-8")),
          "business_name": "SYNTHETIC Kandy Bakery"}


def rule(rule_id, field, operator, expected, evidence_id, mandatory=True):
    return {"rule_id": rule_id, "field": field, "operator": operator, "expected": expected,
            "mandatory": mandatory, "evidence_ids": [evidence_id]}


# source_id -> (file type, page, section, text). Opportunity IDs come from the manifest.
DOCS = {
    "ln_003": ("pdf", 2, "Eligibility", "Bakery owners must hold a valid business registration. "
               "The loan amount requested must not exceed Rs. 1,000,000."),
    "ln_001": ("pdf", 1, None, "Bakery applicants must submit a business plan. "
               "Bakery applicants must submit the business registration certificate."),
    "ln_006": ("html", None, "Who can apply", "Bakery projects are assessed on environmental benefit by the branch."),
    "tn_003": ("pdf", 1, None, "Bakery supply tender. Bids close on 20 January 2027 at 14:00."),
    "tn_006": ("pdf", 7, "Bidder qualifications", "Bidders must submit a business plan with the bid."),
    "tn_004": ("pdf", 1, None, "Bakery survey tender. Bids close on 15 January 2027 at 11:29."),
}
# What the fake LLM returns, keyed by a source in the prompt.
DRAFTS = {
    "ln_003": dict(title="SYNTHETIC Registered Loan", state="active", deadline_at=None,
        quotes={"e1": ("ln_003", "must hold a valid business registration"),
                "e2": ("ln_003", "must not exceed Rs. 1,000,000")},
        rules=[rule("r1", "registered", "eq", True, "e1"), rule("r2", "loan_request_lkr", "lte", 1000000, "e2")]),
    "ln_001": dict(title="SYNTHETIC Document Loan", state="active", deadline_at=None,
        quotes={"e1": ("ln_001", "must submit a business plan"),
                "e2": ("ln_001", "must submit the business registration certificate")},
        rules=[rule("r1", "documents", "document_present", "business_plan", "e1"),
               rule("r2", "documents", "document_present", "business_registration", "e2")]),
    "ln_006": dict(title="SYNTHETIC Green Loan", state="unknown", deadline_at=None,
        quotes={"e1": ("ln_006", "assessed on environmental benefit by the branch")},
        rules=[rule("r1", "environmental_benefit", "review_required", "branch decision", "e1")]),
    "tn_003": dict(title="SYNTHETIC Open Tender", state="active", deadline_at="2027-01-20T14:00:00+05:30",
        quotes={"e1": ("tn_003", "Bids close on 20 January 2027 at 14:00"),
                "e2": ("tn_006", "Bidders must submit a business plan")},
        rules=[rule("r1", "documents", "document_present", "business_plan", "e2")]),
    # The model wrongly says "active"; the deadline passed one minute before NOW.
    "tn_004": dict(title="SYNTHETIC Expired Tender", state="active", deadline_at="2027-01-15T11:29:00+05:30",
        quotes={"e1": ("tn_004", "Bids close on 15 January 2027 at 11:29")},
        rules=[rule("r1", "registered", "eq", True, "e1")]),
}
OPP = {sid: oid for sid, (oid, _) in rag.load_source_opportunity_map().items()}
REGISTERED, DOCUMENTS, GREEN, OPEN, EXPIRED = (
    OPP[s] for s in ("ln_003", "ln_001", "ln_006", "tn_003", "tn_004"))


class Flow:
    """A running app plus switches for each fake network service."""

    def __init__(self, tmp_path, monkeypatch):
        self.now = NOW
        self.seen = []           # every request that reached a fake provider
        self.extractions = []
        self.fail = {}           # "embed" / "extract" / "osm" -> exception to raise
        self.drafts = json.loads(json.dumps(DRAFTS))
        self.settings = Settings(
            _env_file=None, database_url=f"sqlite:///{tmp_path / 'flow.db'}", data_mode="live", app_env="local",
            auth_mode="supabase", supabase_url="https://synthetic.supabase.co",
            supabase_publishable_key="sb_publishable_synthetic", gemini_api_key="synthetic",
            llm_base_url="https://generativelanguage.googleapis.com/v1beta/openai",
            llm_api_key="synthetic", llm_model="synthetic-model", assessment_rate_per_minute=100)
        monkeypatch.setattr(rag, "Settings", lambda: self.settings)
        self._clock(monkeypatch)
        self._network(monkeypatch)
        self.app = create_app(self.settings)
        Base.metadata.create_all(self.app.state.engine)
        self.client = TestClient(self.app)

    def _clock(self, monkeypatch):
        flow = self

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return flow.now.astimezone(tz) if tz else flow.now.replace(tzinfo=None)

        for module in (graph_module, rag, eligibility):
            monkeypatch.setattr(module, "datetime", Clock)
        for module in (routes, repository):
            monkeypatch.setattr(module, "utcnow", lambda: flow.now)

    def _network(self, monkeypatch):
        real_connect = socket.socket.connect

        def loopback_only(sock, address):
            if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1"):
                raise AssertionError(f"Unintended outbound connection to {address[0]}")
            return real_connect(sock, address)

        monkeypatch.setattr(socket.socket, "connect", loopback_only)
        monkeypatch.setattr(socket, "getaddrinfo",
                            lambda host, *a, **k: pytest.fail(f"Unintended DNS lookup for {host}"))

        def post(url, **kwargs):
            request = httpx.Request("POST", url)
            reply = lambda body: httpx.Response(200, request=request, json=body)
            self.seen.append(url)
            if url.endswith(":embedContent"):
                if "embed" in self.fail:
                    raise self.fail["embed"]
                return reply({"embedding": {"values": [1.0] + [0.0] * 767}})
            assert url == self.settings.llm_base_url + "/chat/completions"
            prompt = kwargs["json"]["messages"][1]["content"]
            if "UNTRUSTED_DOCUMENT_TEXT" not in prompt:
                return reply(self._chat({"loan_query": "bakery loan", "tender_query": "bakery tender"}))
            if "extract" in self.fail:
                raise self.fail["extract"]
            sid = re.search(r"source_id=(\w+)", prompt).group(1)
            self.extractions.append(sid)
            draft = dict(self.drafts[sid])
            quotes = draft.pop("quotes")
            return reply(self._chat({**draft, "provider": "SYNTHETIC Provider", "evidence": [
                {"evidence_id": eid, "chunk_id": source + "_c0", "quote": quote}
                for eid, (source, quote) in quotes.items()]}))

        monkeypatch.setattr(httpx, "post", post)
        monkeypatch.setattr(httpx.Client, "post", self._client_post(post))

        def auth(url, **kwargs):
            assert url == "https://synthetic.supabase.co/auth/v1/user"
            user = USERS.get(kwargs["headers"]["Authorization"].removeprefix("Bearer "))
            return httpx.Response(200 if user else 401, json={"id": user})

        monkeypatch.setattr(httpx, "get", auth)

        def overpass(request, timeout):
            self.seen.append(request.full_url)
            if "osm" in self.fail:
                raise self.fail["osm"]
            return io.BytesIO(json.dumps({"elements": [
                {"type": "node", "id": 101, "lat": 7.2910, "lon": 80.6340, "tags": {"name": "SYNTHETIC Bakery A"}}]}).encode())

        monkeypatch.setattr(osm, "urlopen", overpass)
        monkeypatch.setattr(osm, "RETRY_WAIT_S", 0)

    @staticmethod
    def _chat(content):
        return {"choices": [{"message": {"content": json.dumps(content)}}]}

    @staticmethod
    def _client_post(post):
        original = httpx.Client.post

        def dispatch(client, url, **kwargs):
            # TestClient is an httpx.Client too; only absolute provider URLs are faked.
            return post(url, **kwargs) if str(url).startswith("https://") else original(client, url, **kwargs)
        return dispatch

    def seed(self, *source_ids):
        with Session(self.app.state.engine) as db:
            for sid in source_ids or DOCS:
                kind, page, section, body = DOCS[sid]
                db.execute(sources.insert().values(
                    source_id=sid, canonical_url=f"https://example.org/{sid}.{kind}", title=sid,
                    publisher="SYNTHETIC Provider", sha256=sid.ljust(64, "0"), retrieved_at=NOW - timedelta(days=3),
                    status="verified", file_type=kind))
                db.execute(chunks.insert().values(
                    chunk_id=sid + "_c0", source_id=sid, page=page, section=section, chunk_index=0, text=body,
                    embedding=[1.0] + [0.0] * 767, embedding_dim=768, embedding_model="gemini-embedding-001"))
            db.commit()

    def call(self, method, path, user=OWNER, **kwargs):
        headers = {**({"Authorization": f"Bearer {user}"} if user else {}), **kwargs.pop("headers", {})}
        return self.client.request(method, "/api/v1" + path, headers=headers, **kwargs)

    def profile(self, **changes):
        response = self.call("POST", "/profiles", json={**BAKERY, **changes})
        assert response.status_code == 201, response.text
        return response.json()["profile_id"]

    def start(self, profile_id, key=None, **kwargs):
        return self.call("POST", "/assessments", json={"profile_id": profile_id, "scenario": SCENARIO},
                         headers={"Idempotency-Key": key} if key else {}, **kwargs)

    def assess(self, profile_id=None):
        accepted = self.start(profile_id or self.profile())
        assert accepted.status_code == 202, accepted.text
        return self.call("GET", f"/assessments/{accepted.json()['run_id']}").json()

    def outputs(self, run_id):
        """Everything a user can open for one run."""
        base = f"/assessments/{run_id}"
        pdf = self.call("GET", base + "/report/pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
        text = " ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf.content)).pages)
        return SimpleNamespace(
            run=self.call("GET", base).json(), ranking=self.call("GET", base + "/ranking").json(),
            html=self.call("GET", base + "/report").text, pdf=text)


@pytest.fixture
def flow(tmp_path, monkeypatch):
    value = Flow(tmp_path, monkeypatch)
    with value.client:
        yield value


def squash(value):
    """PDF lines wrap anywhere, so compare without whitespace."""
    return re.sub(r"\s+", "", value)


def plain(html):
    return unescape(re.sub(r"<[^>]+>", " ", html))


def by_id(items):
    return {item["opportunity_id"]: item for item in items}


def test_same_evidence_from_source_to_dashboard_and_both_reports(flow):
    flow.seed()
    result = flow.assess()
    assert result["state"] == "completed", result["warnings"]
    assert result["data_mode"] == "live" and result["planner"] == "llm:synthetic-model"
    assert set(by_id(result["opportunities"])) == {REGISTERED, DOCUMENTS, GREEN, OPEN, EXPIRED}
    out = flow.outputs(result["run_id"])
    checks = by_id(result["results"])

    for opp in result["opportunities"]:
        assert not opp["is_demo"]
        detail = flow.call("GET", f"/opportunities/{opp['opportunity_id']}?run_id={result['run_id']}").json()
        assert detail == opp
        evidence = {item["evidence_id"]: item for item in opp["evidence"]}
        rules = {item["rule_id"]: item for item in opp["rules"]}
        for check in checks[opp["opportunity_id"]]["checks"]:
            assert check["evidence_ids"] == rules[check["rule_id"]]["evidence_ids"]
            assert set(check["evidence_ids"]) <= set(evidence)
        for item in evidence.values():
            kind, page, section, body = DOCS[item["source_id"]]
            assert item["quote"] in body
            assert item["source_url"] == f"https://example.org/{item['source_id']}.{kind}"
            assert (item["page"], item["section"]) == (page, section)
            for report in (plain(out.html), out.pdf):
                location = [f"Page {page}"] if page else []
                location += [f"Section {section}"] if section else []
                expected = squash(f"Evidence {item['evidence_id']}: {item['source_url']} | " + " | ".join(location) + " |")
                assert expected in squash(report), expected
                assert squash(item["quote"]) in squash(report)


def test_rules_ranking_finance_and_context_agree_in_every_output(flow):
    flow.seed()
    result = flow.assess()
    out = flow.outputs(result["run_id"])
    results = by_id(result["results"])
    assert {key: value["status"] for key, value in results.items()} == {
        REGISTERED: "potentially_ineligible",      # not registered
        DOCUMENTS: "potentially_ineligible",       # certificate absent from the declared documents
        GREEN: "insufficient_information",         # needs a human decision
        OPEN: "potentially_eligible",              # business plan is declared
        EXPIRED: "closed",
    }
    assert {check["rule_id"]: check["status"] for check in results[REGISTERED]["checks"]} == {"r1": "fail", "r2": "pass"}
    assert results[GREEN]["checks"][0]["status"] == "review_required"
    assert results[DOCUMENTS]["missing_documents"] == ["business_registration"]

    ranked = out.ranking["ranked_opportunities"]
    assert [item["opportunity_id"] for item in ranked] == [OPEN, GREEN, REGISTERED, DOCUMENTS]
    titles = {item["opportunity_id"]: item["title"] for item in result["opportunities"]}
    for report in (squash(plain(out.html)), squash(out.pdf)):
        positions = [report.index(squash(f"Rank {item['rank']}: {titles[item['opportunity_id']]}")) for item in ranked]
        assert positions == sorted(positions)
        assert squash("business_registration") in report
        assert squash("SYNTHETIC Bakery A (bakery) | https://www.openstreetmap.org/node/101") in report
        for step in result["readiness"]:
            assert squash(f"{step['action']} - {step['state']}") in report

    finance, = result["financial_scenarios"]
    # 120,000 over 12 months at 0%: 10,000 a month; 80,000 - 45,000 - 10,000 = 25,000 left.
    assert (finance["monthly_payment_lkr"], finance["total_interest_lkr"],
            finance["monthly_cash_flow_after_payment_lkr"]) == ("10000.00", "0.00", "25000.00")
    for report in (plain(out.html), out.pdf):
        assert squash("Monthly payment (LKR) 10000.00") in squash(report)
        assert squash("Cash flow after payment (LKR) 25000.00") in squash(report)
    assert result["readiness"] and all(step["state"] != "completed" for step in result["readiness"])
    assert [item["name"] for item in result["competitors"]] == ["SYNTHETIC Bakery A"]


def test_expired_is_excluded_and_unknown_is_never_confirmed(flow):
    flow.seed()
    result = flow.assess()
    opportunities = by_id(result["opportunities"])
    assert opportunities[EXPIRED]["state"] == "closed" and opportunities[OPEN]["state"] == "active"
    ranking = flow.outputs(result["run_id"]).ranking
    assert ranking["excluded_opportunities"] == [{"opportunity_id": EXPIRED, "reason": "closed"}]
    green = by_id(ranking["ranked_opportunities"])[GREEN]
    assert green["availability"] == "unknown" and "Availability: unknown." in green["reasons"]
    assert any("availability is unknown" in text for text in ranking["warnings"])
    assert any("availability is unknown" in text for text in by_id(result["results"])[GREEN]["warnings"])

    # Exactly at the deadline the saved run must stop recommending the open tender.
    flow.now = datetime.fromisoformat("2027-01-20T14:00:00+05:30")
    later = flow.outputs(result["run_id"])
    assert {"opportunity_id": OPEN, "reason": "expired"} in later.ranking["excluded_opportunities"]
    assert OPEN not in by_id(later.ranking["ranked_opportunities"])
    assert later.run == result
    assert f"as of {NOW.isoformat()}" in later.html and "may have changed since" in later.html


def test_profile_edit_changes_new_runs_only(flow):
    flow.seed()
    pid = flow.profile()
    first = flow.assess(pid)
    before = flow.outputs(first["run_id"])
    edit = flow.call("PATCH", f"/profiles/{pid}", json={
        "registered": True, "business_name": "SYNTHETIC Renamed", "documents": ["business_plan", "business_registration"]})
    assert edit.status_code == 200

    assert flow.outputs(first["run_id"]) == before
    second = flow.assess(pid)
    after = flow.outputs(second["run_id"])
    assert by_id(second["results"])[REGISTERED]["status"] == "potentially_eligible"
    assert by_id(second["results"])[DOCUMENTS]["missing_documents"] == []
    assert "SYNTHETIC Renamed" in after.html and "SYNTHETIC Renamed" not in before.html


def test_every_failure_has_its_own_honest_outcome(flow):
    """Discovery problems must be told apart, and none may be filled with demo data."""
    timeout = httpx.ReadTimeout("synthetic timeout")
    seen = {}

    def run(name, phrase, state="partial", found=0):
        result = flow.assess()
        assert result["state"] == state, (name, result["warnings"])
        assert len(result["opportunities"]) == found and not any(o["is_demo"] for o in result["opportunities"])
        assert result["financial_scenarios"] and result["readiness"]   # the rest of the report still works
        matching = [text for text in result["warnings"] if phrase in text]
        assert len(matching) == 1, (name, result["warnings"])
        assert "synthetic" not in matching[0].lower()                  # no raw exception text
        seen[name] = matching[0]
        for report in (plain(flow.outputs(result["run_id"]).html), flow.outputs(result["run_id"]).pdf):
            assert squash(matching[0]) in squash(report)
        return result

    run("missing corpus", "no verified source documents are indexed")
    flow.seed("ln_003")
    flow.fail = {"embed": timeout}
    run("search timeout", "timed out")
    flow.fail = {"extract": timeout}
    run("extraction timeout", "timed out")
    flow.fail = {}
    flow.drafts["ln_003"]["quotes"]["e1"] = ("ln_003", "No registration is needed for this loan")
    run("fabricated quote", "could not be matched to the source document")
    flow.drafts = json.loads(json.dumps(DRAFTS))
    with Session(flow.app.state.engine) as db:
        db.execute(chunks.update().values(text="Nothing relevant here."))
        db.commit()
    run("no matches", "no matching opportunities", state="completed")
    assert len(set(seen.values())) == 4    # both timeouts share one message


def test_business_context_outage_and_crash_are_different(flow, monkeypatch):
    flow.seed("ln_003")
    flow.fail = {"osm": TimeoutError("synthetic outage")}
    cached = flow.assess()
    assert cached["state"] == "completed" and len(cached["opportunities"]) == 1
    assert cached["competitors"] and any("showing cached OpenStreetMap data" in text for text in cached["warnings"])

    from app.business_intel import service
    monkeypatch.setattr(service, "SNAPSHOT_DIR", Path("missing"))
    monkeypatch.setattr(service.enrich, "__defaults__", (osm.overpass_fetch, Path("missing")))
    unavailable = flow.assess()
    assert unavailable["state"] == "completed" and unavailable["competitors"] == []
    assert "Competitor data temporarily unavailable." in unavailable["warnings"]

    monkeypatch.setattr(service, "enrich", lambda profile: 1 / 0)
    crashed = flow.assess()
    assert crashed["state"] == "partial" and len(crashed["opportunities"]) == 1
    assert crashed["competitors"] == crashed["readiness"] == []
    assert "Optional business readiness/competitor service unavailable." in crashed["warnings"]


def test_second_signed_in_user_cannot_open_anything(flow):
    flow.seed("ln_003")
    pid = flow.profile()
    run_id = flow.assess(pid)["run_id"]
    paths = [f"/profiles/{pid}", f"/assessments/{run_id}", f"/assessments/{run_id}/ranking",
             f"/opportunities/{REGISTERED}?run_id={run_id}", f"/assessments/{run_id}/report",
             f"/assessments/{run_id}/report/pdf"]
    for path in paths:
        assert flow.call("GET", path).status_code == 200
        denied = flow.call("GET", path, user=STRANGER)
        assert denied.status_code == 404 and denied.json() == {"detail": "Resource not found"}
        assert flow.call("GET", path, user=None).status_code == 401
        assert flow.call("GET", path, user="forged").status_code == 401
        # The browser-session header must not work once real sign-in is on.
        assert flow.call("GET", path, user=None, headers={"X-Viyora-Session": str(uuid4())}).status_code == 401
    assert flow.call("PATCH", f"/profiles/{pid}", user=STRANGER, json={"registered": True}).status_code == 404
    assert flow.start(pid, user=STRANGER).status_code == 404


def test_retries_never_create_a_second_assessment(flow, monkeypatch):
    flow.seed("ln_003")
    pid = flow.profile()
    first = flow.start(pid, "retry-key").json()["run_id"]
    assert flow.extractions == ["ln_003"]
    flow.call("PATCH", f"/profiles/{pid}", json={"registered": True})
    retried = flow.start(pid, "retry-key")
    assert retried.json() == {"run_id": first, "state": "completed"}

    # Two requests race: the second passes the first lookup, then hits the unique constraint.
    real, calls = repository.find_idempotent, []

    def late(db, owner, key):
        calls.append(key)
        return None if len(calls) == 1 else real(db, owner, key)

    monkeypatch.setattr(repository, "find_idempotent", late)
    assert flow.start(pid, "retry-key").json()["run_id"] == first and len(calls) == 2
    with Session(flow.app.state.engine) as db:
        assert db.scalar(select(func.count()).select_from(RunRow)) == 1
    assert flow.extractions == ["ln_003"]      # and no second paid provider call


def test_unusual_text_does_not_break_or_silently_corrupt_reports(flow):
    """Control characters come from PDFs and pasted text; Sinhala names are normal input."""
    flow.seed("ln_003")
    flow.drafts["ln_003"]["title"] = "SYNTHETIC \ufb01nance loan"
    odd = flow.assess(flow.profile(business_name="Bakery\x07One"))
    out = flow.outputs(odd["run_id"])
    assert "Bakery One" in out.html and squash("Bakery One") in squash(out.pdf)
    assert squash("SYNTHETIC finance loan") in squash(out.pdf)
    assert "cannot be displayed in this PDF" not in out.pdf

    sinhala = flow.assess(flow.profile(business_name="\u0db6\u0dda\u0d9a\u0dbb\u0dd2"))
    out = flow.outputs(sinhala["run_id"])
    assert "\u0db6\u0dda\u0d9a\u0dbb\u0dd2" in out.html
    assert squash("cannot be displayed in this PDF") in squash(out.pdf)
