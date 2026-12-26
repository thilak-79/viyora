"""Write evaluation/data/citation_audit.csv from the readiness steps, for a human auditor.

Never overwrites an existing sheet."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = ROOT / "backend" / "app" / "business_intel" / "data" / "readiness_steps.json"
OUT = ROOT / "evaluation" / "data" / "citation_audit.csv"
FIELDS = ["claim_id", "claim", "source_url", "locator", "supported", "auditor", "comment"]


def rows_from(steps):
    return [{"claim_id": s["step_id"], "claim": s["action"], "source_url": s["source_url"],
             "locator": s.get("locator", ""), "supported": "", "auditor": "", "comment": ""} for s in steps]


def main():
    if OUT.exists():
        sys.exit(f"{OUT.name} already exists; not overwritten")
    rows = rows_from(json.loads(STEPS.read_text(encoding="utf-8")))
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} claims to {OUT}")


if __name__ == "__main__":
    main()
