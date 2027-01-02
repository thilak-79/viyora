"""Copy reviewer decisions from docs/REVIEWER_VIEW.csv into gold_cases.csv.

Usage: python tools/apply_review.py "Reviewer Name"
Blank 'agree' rows are left unreviewed and therefore unscored."""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {"potentially_eligible", "potentially_ineligible", "insufficient_information", "closed"}


def apply(view, gold, reviewer):
    """Update gold rows in place; return (applied, errors)."""
    by_id = {r["case_id"]: r for r in gold}
    applied, errors = 0, []
    for v in view:
        agree = (v.get("agree (y/n)") or "").strip().lower()
        fixed = (v.get("correct_status") or "").strip().lower()
        row = by_id.get(v["case_id"])
        if not agree:
            if not fixed:
                continue
            if row is not None and fixed in STATUSES:  # blind sheet: compare with the draft
                agree = "y" if fixed == row["expected_status"] else "n"
                fixed = "" if agree == "y" else fixed
        comment = (v.get("comment") or "").strip()
        if row is None:
            errors.append(f"{v['case_id']}: not in gold_cases.csv")
        elif agree == "y" and not fixed:
            row["reviewer"] = reviewer
            applied += 1
        elif agree == "n" and fixed in STATUSES:
            row["expected_status"] = fixed
            row["reviewer"] = reviewer
            row["notes"] += f" Reviewer correction: {comment or 'no comment'}"
            applied += 1
        else:
            errors.append(f"{v['case_id']}: use y, or n with a valid correct_status")
    return applied, errors


def main():
    if len(sys.argv) not in (2, 3) or not sys.argv[1].strip():
        sys.exit('Usage: python tools/apply_review.py "Reviewer Name" [review.csv]')
    path = ROOT / "evaluation" / "data" / "gold_cases.csv"
    sheet = Path(sys.argv[2]) if len(sys.argv) == 3 else ROOT / "docs" / "REVIEWER_VIEW.csv"
    with open(sheet, encoding="utf-8-sig", newline="") as f:
        view = list(csv.DictReader(f))
    with open(path, encoding="utf-8-sig", newline="") as f:
        gold = list(csv.DictReader(f))
    applied, errors = apply(view, gold, sys.argv[1].strip())
    if errors:
        sys.exit("Nothing saved:\n" + "\n".join(errors))
    if not applied:
        sys.exit("No decisions filled in; nothing saved")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(gold[0]))
        w.writeheader()
        w.writerows(gold)
    print(f"Reviewed {applied} of {len(gold)} cases")


if __name__ == "__main__":
    main()
