"""Write sample enrich() JSON from the saved snapshots (no network).
Usage: python tools/sample_outputs.py"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.business_intel import service


def offline(*args):
    raise OSError("offline on purpose")


def main():
    out = ROOT / "docs" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    cases = {s: {"sector": s, "district": "Kandy", "registered": False} for s in ("bakery", "grocery", "tailoring")}
    cases["unavailable"] = {"sector": "bakery", "district": "Galle", "registered": None}
    for name, profile in cases.items():
        result = service.enrich(profile, fetch=offline, snapshot_dir=ROOT / "data")
        data = result.model_dump(mode="json") if hasattr(result, "model_dump") else result
        (out / f"enrich_{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"enrich_{name}.json: {len(data['competitors'])} competitors, {len(data['readiness'])} steps")


if __name__ == "__main__":
    main()
