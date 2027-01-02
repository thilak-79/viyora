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


def test_only_verified_steps_are_confirmed():
    r = enrich(PROFILE, fetch=fake_fetch)
    states = {s.step_id: s.state for s in r.readiness}
    checked = {"tax_01", "reg_01", "food_01", "food_02", "food_03"}
    assert all((state == "confirmed") == (step in checked) for step, state in states.items())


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


def test_doubtful_records_are_flagged_not_removed():
    def fetch(*a):
        return [{"id": "way/553807202", "lat": 7.29, "lon": 80.63, "tags": {"name": "A"}},
                {"id": "node/1", "lat": 7.30, "lon": 80.64, "tags": {"name": "B"}}]
    r = enrich({"sector": "grocery", "district": "Kandy"}, fetch=fetch)
    assert len(r.competitors) == 2
    assert any(w.startswith("1 of these records") for w in r.warnings)
