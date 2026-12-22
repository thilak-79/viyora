"""Generate DRAFT gold cases covering every combination of profile field values (incl. null).
expected_status, candidate_id, rule_ref, labeler, reviewer are left BLANK on purpose:
labels must come from reading the official clause, not from module 4's code.
Usage: python tools/make_case_matrix.py --out evaluation/data/gold_cases_draft.csv [--fields fields.json]"""
import argparse, csv, hashlib, itertools, json
from pathlib import Path

DEFAULT_FIELDS = {"registered": [True, False, None],
                  "years_operating": [0, 3, None],
                  "capital_lkr": [100000, 1000000, None]}
COLS = ["case_id", "profile_json", "candidate_id", "rule_ref", "expected_status",
        "labeler", "reviewer", "split", "notes"]


def split_of(case_id, holdout_pct=30):
    """Deterministic split from the id, so the holdout never changes between runs."""
    return "holdout" if int(hashlib.sha256(case_id.encode()).hexdigest(), 16) % 100 < holdout_pct else "dev"


def build(fields, holdout_pct=30):
    names = list(fields)
    rows = []
    for i, combo in enumerate(itertools.product(*fields.values()), 1):
        cid = f"G{i:03d}"
        rows.append({"case_id": cid, "profile_json": json.dumps(dict(zip(names, combo))),
                     "candidate_id": "", "rule_ref": "", "expected_status": "", "labeler": "",
                     "reviewer": "", "split": split_of(cid, holdout_pct),
                     "notes": "DRAFT: label from the source clause"})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--fields")
    ap.add_argument("--holdout-pct", type=int, default=30)
    ap.add_argument("--force", action="store_true", help="overwrite an existing file (labels are lost)")
    a = ap.parse_args(argv)
    if Path(a.out).exists() and not a.force:
        raise SystemExit(f"{a.out} already exists and may hold your labels. Use a new name, or --force.")
    fields = json.load(open(a.fields, encoding="utf-8")) if a.fields else DEFAULT_FIELDS
    rows = build(fields, a.holdout_pct)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} draft cases -> {a.out} (holdout {sum(r['split']=='holdout' for r in rows)})")
    return rows


if __name__ == "__main__":
    main()
