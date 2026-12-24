"""Save OpenStreetMap snapshots for the offline demo fallback.
From a Geofabrik extract (needs: pip install osmium):
    python tools/osm_snapshot.py --all --pbf <path to sri-lanka-latest.osm.pbf>
From the live Overpass server:
    python tools/osm_snapshot.py --all
Records are from OpenStreetMap contributors (ODbL). Counts cover observed records only."""
import argparse, csv, json, re, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.business_intel.enrich import (CATEGORY_TAGS, DISTRICT_CENTRES, _haversine_m,
                                       clean_elements, overpass_fetch, record_url)

COLS = ["name", "category", "lat", "lon", "osm_id", "retrieved_at", "source_url", "data_date", "matched_tag"]


def matched_tag(tags: dict, wanted: list) -> str:
    for key, pattern in wanted:
        if re.fullmatch(pattern, tags.get(key, "")):
            return f"{key}={tags[key]}"
    return ""


def select(elements, centre, radius, wanted):
    """Elements that carry a wanted tag and lie within radius of centre."""
    return [e for e in elements if matched_tag(e.get("tags", {}), wanted)
            and _haversine_m(centre, (e["lat"], e["lon"])) <= radius]


def read_pbf(path):
    """Shop/craft nodes and ways from an extract. A way uses the middle of its bounding box
    (as Overpass 'out center' does). Multipolygon relations are not read."""
    import osmium
    out = []
    fp = osmium.FileProcessor(str(path)).with_locations().with_filter(osmium.filter.KeyFilter("shop", "craft"))
    for o in fp:
        if o.is_node():
            out.append({"id": f"node/{o.id}", "lat": o.location.lat, "lon": o.location.lon, "tags": dict(o.tags)})
        elif o.is_way():
            pts = [(n.lat, n.lon) for n in o.nodes if n.location.valid()]
            if pts:
                lats, lons = [p[0] for p in pts], [p[1] for p in pts]
                out.append({"id": f"way/{o.id}", "lat": (min(lats) + max(lats)) / 2,
                            "lon": (min(lons) + max(lons)) / 2, "tags": dict(o.tags)})
    header = osmium.io.Reader(str(path))
    stamp = header.header().get("osmosis_replication_timestamp", "")
    header.close()
    return out, stamp[:10]


def write(sector, elements, out, data_date=""):
    kept, inactive, repeats = clean_elements(elements)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for e in kept:
            w.writerow({"name": e.get("tags", {}).get("name", ""), "category": sector,
                        "lat": round(e["lat"], 7), "lon": round(e["lon"], 7), "osm_id": e.get("id", ""),
                        "retrieved_at": date.today().isoformat(), "source_url": record_url(e.get("id")),
                        "data_date": data_date,
                        "matched_tag": matched_tag(e.get("tags", {}), CATEGORY_TAGS[sector])})
    # A zero-record CSV has no rows to carry the date, so record that the search did run.
    Path(out).with_suffix(".meta.json").write_text(json.dumps(
        {"retrieved_at": date.today().isoformat(), "data_date": data_date, "records": len(kept)}), encoding="utf-8")
    return len(kept), inactive, repeats


def snapshot(sector, district, radius, out, fetch=overpass_fetch):
    centre = DISTRICT_CENTRES[district.lower()]
    return write(sector, fetch(centre[0], centre[1], radius, CATEGORY_TAGS[sector]), out)[0]


def main(argv=None):
    ap = argparse.ArgumentParser()
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--sector", choices=list(CATEGORY_TAGS))
    group.add_argument("--all", action="store_true")
    ap.add_argument("--district", default="Kandy")
    ap.add_argument("--radius", type=int, default=2000)
    ap.add_argument("--pbf", help="Geofabrik .osm.pbf file; omit to use Overpass")
    ap.add_argument("--out-dir", default=str(ROOT / "data"))
    a = ap.parse_args(argv)
    district = a.district.lower()
    centre = DISTRICT_CENTRES[district]
    elements, data_date = None, ""
    if a.pbf:
        if not Path(a.pbf).is_file():
            raise SystemExit(f"File not found: {a.pbf}")
        try:
            elements, data_date = read_pbf(a.pbf)
        except ImportError:
            raise SystemExit("Package missing. Run: python -m pip install osmium")
    failed = False
    for sector in (CATEGORY_TAGS if a.all else [a.sector]):
        out = Path(a.out_dir) / f"osm_{district}_{sector}.csv"
        wanted = CATEGORY_TAGS[sector]
        try:
            found = (select(elements, centre, a.radius, wanted) if elements is not None
                     else overpass_fetch(centre[0], centre[1], a.radius, wanted))
        except (OSError, RuntimeError, ValueError) as err:
            print(f"{sector}: request failed, nothing saved: {err}")
            failed = True
            continue
        n, inactive, repeats = write(sector, found, out, data_date)
        print(f"{sector}: {n} records saved to {out} (removed {repeats} duplicate, {inactive} inactive)")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
