"""Draw competitor maps and a summary table from the saved OSM snapshots (offline).

Usage: python tools/competitor_map.py
Writes docs/figures/competitor_map.png and competitor_summary.csv."""
import csv
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.business_intel.enrich import DISTRICT_CENTRES

CENTRE = DISTRICT_CENTRES["kandy"]
RADIUS_M = 2000
SECTORS = ["bakery", "grocery", "tailoring"]
# Names or tags that look wrong. Still counted; marked for a human check.
DOUBTFUL = {"node/1837320480", "way/553807202", "way/573048552"}


def offset_m(lat, lon, centre=CENTRE):
    """East and north metres from the centre (flat approximation, fine at this scale)."""
    north = (lat - centre[0]) * 111_320
    east = (lon - centre[1]) * 111_320 * math.cos(math.radians(centre[0]))
    return east, north


def summarise(rows):
    dist = [math.hypot(*offset_m(float(r["lat"]), float(r["lon"]))) for r in rows]
    return {"within_500m": sum(d <= 500 for d in dist),
            "within_1000m": sum(d <= 1000 for d in dist),
            "within_2000m": sum(d <= RADIUS_M for d in dist),
            "doubtful": sum(r["osm_id"] in DOUBTFUL for r in rows),
            "nearest_m": round(min(dist)) if dist else ""}


def load(sector):
    stem = ROOT / "data" / f"osm_kandy_{sector}"
    with open(stem.with_suffix(".csv"), encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows, json.loads(stem.with_suffix(".meta.json").read_text(encoding="utf-8"))


def main():
    out = ROOT / "docs" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, len(SECTORS), figsize=(15, 5.8), sharex=True, sharey=True)
    table, dates = [], set()
    for ax, sector in zip(axes, SECTORS):
        rows, _ = load(sector)
        dates.update(r["data_date"] for r in rows)
        table.append({"sector": sector, **summarise(rows)})
        for doubtful, marker, colour, label in [(False, "o", "#1f5fa8", "observed record"),
                                                (True, "x", "#c0392b", "needs check")]:
            pts = [offset_m(float(r["lat"]), float(r["lon"])) for r in rows
                   if (r["osm_id"] in DOUBTFUL) == doubtful]
            if pts:
                ax.scatter(*zip(*pts), marker=marker, color=colour, label=label)
        for radius in (500, 1000, RADIUS_M):
            ax.add_patch(plt.Circle((0, 0), radius, fill=False, color="grey", lw=0.6, ls="--"))
        ax.scatter(0, 0, marker="+", s=120, color="black", label="Kandy centre (approx.)")
        ax.set_title(f"{sector.title()}: {len(rows)} observed")
        if not rows:
            ax.text(0, -900, "None recorded in OpenStreetMap.\nThis does not show there are none.",
                    ha="center", fontsize=9)
        ax.set_aspect("equal")
        ax.set_xlim(-2150, 2150)
        ax.set_ylim(-2150, 2150)
        ax.set_xlabel("metres east")
    axes[0].set_ylabel("metres north")
    handles = {l: h for ax in axes for h, l in zip(*ax.get_legend_handles_labels())}
    fig.legend(handles.values(), handles.keys(), loc="upper center", ncol=3, frameon=False)
    fig.text(0.5, 0.02, f"Map data {', '.join(sorted(dates))}, (c) OpenStreetMap contributors (ODbL). "
             "Indicative counts; rings at 500 m, 1 km, 2 km.", ha="center", fontsize=9)
    fig.savefig(out / "competitor_map.png", dpi=160)
    plt.close(fig)
    with open(out / "competitor_summary.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    for row in table:
        print(row)


if __name__ == "__main__":
    main()
