import json, ssl, urllib.error
import pytest
from app.business_intel import enrich as core, service, net

PROFILE = {"sector": "bakery", "district": "Kandy", "registered": False}
ONE = lambda *a: [{"lat": 7.2910, "lon": 80.6340, "tags": {"name": "A"}}]


def run(*a, **k):
    r = service.enrich(*a, **k)
    return r.model_dump(mode="json") if hasattr(r, "model_dump") else r


def down(*a):
    raise OSError("offline")


def test_shape_and_never_completed():
    r = run(PROFILE, fetch=ONE, snapshot_dir="nowhere")
    assert set(r) == {"readiness", "competitors", "warnings"}
    assert all(s["state"] in {"missing", "needs_review"} for s in r["readiness"])
    assert "distance_m" not in r["competitors"][0]
    assert any("Indicative only" in w for w in r["warnings"])


def test_output_accepted_by_captains_contract():
    models = pytest.importorskip("app.schemas.models", reason="captain's schemas not in this folder")
    profile = models.BusinessProfile(profile_id="00000000-0000-0000-0000-000000000001", sector="bakery",
                                     idea="x", district="Kandy", business_stage="idea", registered=False)
    models.ContextResult.model_validate(service.enrich(profile, fetch=ONE, snapshot_dir="nowhere"))


def test_snapshot_fallback(tmp_path):
    (tmp_path / "osm_kandy_bakery.csv").write_text(
        "name,category,lat,lon,osm_id,retrieved_at,source_url\nB,bakery,7.291,80.634,1,2026-12-22,x\n", encoding="utf-8")
    r = run(PROFILE, fetch=down, snapshot_dir=tmp_path)
    assert r["competitors"][0]["name"] == "B" and r["competitors"][0]["retrieved_at"].startswith("2026-12-22")
    assert any("cached" in w for w in r["warnings"])


def test_no_data_gives_warning_not_zero():
    r = run(PROFILE, fetch=down, snapshot_dir="nowhere")
    assert r["competitors"] == [] and any("unavailable" in w for w in r["warnings"])


class _Resp:
    def __init__(self, body): self.body = json.dumps(body).encode()
    def read(self, *a): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): pass


def test_overpass_reads_buildings_and_rejects_runtime_error(monkeypatch):
    way = {"elements": [{"type": "way", "id": 5, "center": {"lat": 7.29, "lon": 80.63}, "tags": {}}]}
    monkeypatch.setattr(core, "urlopen", lambda req, timeout: _Resp(way))
    assert core.overpass_fetch(7.29, 80.63, 100, core.CATEGORY_TAGS["bakery"])[0]["lat"] == 7.29
    monkeypatch.setattr(core, "urlopen", lambda req, timeout: _Resp({"remark": "runtime error: timeout", "elements": []}))
    with pytest.raises(RuntimeError):
        core.overpass_fetch(7.29, 80.63, 100, core.CATEGORY_TAGS["bakery"])


def test_certificate_checking_stays_on():
    ctx = net.ssl_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname


def test_busy_server_is_retried_once(monkeypatch):
    calls = []

    def flaky(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError("u", 502, "Bad Gateway", {}, None)
        return _Resp({"elements": []})

    monkeypatch.setattr(core, "urlopen", flaky)
    monkeypatch.setattr(core, "RETRY_WAIT_S", 0)
    assert core.overpass_fetch(7.29, 80.63, 100, core.CATEGORY_TAGS["bakery"]) == [] and len(calls) == 2
