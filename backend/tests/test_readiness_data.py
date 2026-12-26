import json
from app.business_intel.enrich import DATA, enrich

STEPS = json.loads((DATA / "readiness_steps.json").read_text(encoding="utf-8"))


def ids(**profile):
    return {s.step_id for s in enrich(profile, fetch=lambda *a: []).readiness}


def test_every_step_names_its_source():
    assert all(s["source_url"].startswith("https://") and s["locator"] and s["source_id"] for s in STEPS)


def test_unverified_steps_are_never_confirmed():
    states = {s.step_id: s.state for s in enrich({"sector": "bakery", "district": "Kandy"}, fetch=lambda *a: []).readiness}
    assert all(states[s["step_id"]] == "needs_review" for s in STEPS if not s["verified"] and s["step_id"] in states)


def test_steps_follow_profile():
    assert {"reg_01", "lic_01", "tax_01", "food_01", "food_02", "env_01"} <= ids(sector="Bakery", district="Kandy", registered=False)
    other = ids(sector="tailoring", district="Kandy", registered=True)
    assert "food_01" not in other and "reg_01" not in other and "tax_01" in other
