from app.business_intel.enrich import enrich

PROFILE = {"sector": "bakery", "district": "Kandy", "registered": False}


def fake_fetch(lat, lon, radius, tag):
    return [{"lat": 7.2910, "lon": 80.6340, "tags": {"name": "Test Bakery"}},
            {"lat": 7.2950, "lon": 80.6400, "tags": {}}]


def test_competitors_sorted_and_sourced():
    r = enrich(PROFILE, fetch=fake_fetch)
    assert len(r.competitors) == 2
    assert r.competitors[0].distance_m <= r.competitors[1].distance_m
    assert all(c.source_url for c in r.competitors)
    assert r.competitor_summary.observed_count == 2


def test_unverified_steps_need_review():
    r = enrich(PROFILE, fetch=fake_fetch)
    assert r.readiness and all(s.state == "needs_review" for s in r.readiness)


def test_fetch_failure_is_graceful():
    def boom(*a): raise TimeoutError
    r = enrich(PROFILE, fetch=boom)
    assert r.competitors == [] and "temporarily unavailable" in " ".join(r.warnings)


def test_unsupported_scope_warns_not_invents():
    r = enrich({"sector": "mining", "district": "Galle"}, fetch=fake_fetch)
    assert r.competitors == [] and r.competitor_summary is None and r.warnings


def test_registered_true_skips_registration_step():
    r = enrich({**PROFILE, "registered": True}, fetch=fake_fetch)
    assert all(s.step_id != "reg_01" for s in r.readiness)
