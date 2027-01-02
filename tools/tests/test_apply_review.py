import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from apply_review import apply


def gold():
    return [{"case_id": c, "expected_status": "insufficient_information", "reviewer": "", "notes": "x"} for c in "abc"]


def view(case, agree, fixed=""):
    return {"case_id": case, "agree (y/n)": agree, "correct_status": fixed, "comment": ""}


def test_agree_correct_and_blank():
    g = gold()
    applied, errors = apply([view("a", "Y"), view("b", "n", "potentially_eligible"), view("c", "")], g, "R")
    assert (applied, errors) == (2, [])
    assert [r["reviewer"] for r in g] == ["R", "R", ""]
    assert g[1]["expected_status"] == "potentially_eligible"


def test_bad_rows_are_reported():
    applied, errors = apply([view("a", "n"), view("b", "maybe"), view("z", "y")], gold(), "R")
    assert applied == 0 and len(errors) == 3


def test_blind_sheet_compares_with_draft():
    g = gold()
    applied, errors = apply([view("a", "", "insufficient_information"), view("b", "", "potentially_eligible")], g, "R")
    assert (applied, errors) == (2, [])
    assert g[0]["expected_status"] == "insufficient_information" and "correction" not in g[0]["notes"]
    assert g[1]["expected_status"] == "potentially_eligible" and "correction" in g[1]["notes"]
