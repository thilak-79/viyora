"""Save a reproducible OpenStreetMap snapshot (for the offline demo fallback and for the paper).
Usage: python tools/osm_snapshot.py --sector bakery --district Kandy --radius 3000 --out data/osm_kandy_bakery.csv
Credit OpenStreetMap contributors (ODbL). Counts cover observed records only."""
import argparse, csv, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.business_intel.enrich import (CATEGORY_TAGS, DISTRICT_CENTRES, OSM_SOURCE, overpass_fetch)

COLS = ["name", "category", "lat", "lon", "osm_id", "retrieved_at", "source_url"]


def snapshot(sector, district, radius, out, fetch=overpass_fetch):
    centre = DISTRICT_CENTRES[district.lower()]
    els = fetch(centre[0], centre[1], radius, CATEGORY_TAGS[sector])
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader()
        for e in els:
            w.writerow({"name": e.get("tags", {}).get("name", ""), "category": sector, "lat": e["lat"],
                        "lon": e["lon"], "osm_id": e.get("id", ""), "retrieved_at": date.today().isoformat(),
                        "source_url": OSM_SOURCE})
    return len(els)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sector", required=True, choices=list(CATEGORY_TAGS))
    ap.add_argument("--district", default="Kandy"); ap.add_argument("--radius", type=int, default=3000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        n = snapshot(a.sector, a.district, a.radius, a.out)
    except (OSError, RuntimeError, ValueError) as err:
        raise SystemExit(f"OpenStreetMap request failed, nothing saved: {err}\nRun: python tools\\check_setup.py --online")
    print(f"{n} records saved to {a.out}")


if __name__ == "__main__":
    main()
