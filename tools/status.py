"""Print what is still pending for Module 5."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    steps = json.loads((ROOT / "backend/app/business_intel/data/readiness_steps.json").read_text(encoding="utf-8"))
    print("Readiness steps not verified:", ", ".join(s["step_id"] for s in steps if not s["verified"]) or "none")
    cases = read(ROOT / "evaluation/data/gold_cases.csv")
    for split in sorted({c["split"] for c in cases}):
        group = [c for c in cases if c["split"] == split]
        print(f"Cases reviewed ({split}): {sum(bool(c['reviewer'].strip()) for c in group)} of {len(group)}")
    claims = read(ROOT / "evaluation/data/citation_audit.csv")
    done = sum(bool(c["supported"].strip() and c["auditor"].strip()) for c in claims)
    print(f"Citation claims audited: {done} of {len(claims)}")


if __name__ == "__main__":
    main()
