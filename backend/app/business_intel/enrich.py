"""Module 5: enrich(profile) -> readiness steps + competitor context.
Never invents sources: unverified steps stay needs_review, no data -> warning."""
import json, math, urllib.parse, urllib.request
from pathlib import Path
from typing import Callable, Optional
from .schemas import Competitor, CompetitorSummary, EnrichResult, ReadinessStep

DATA = Path(__file__).parent / "data"
OSM_SOURCE = "https://www.openstreetmap.org/copyright"
CATEGORY_TAGS = {  # Viyora category -> OSM tag
    "bakery": ("shop", "bakery"),
    "grocery": ("shop", "supermarket"),
    "tailoring": ("craft", "tailor"),
}
DISTRICT_CENTRES = {"kandy": (7.2906, 80.6337)}  # approximate, pilot only


def _haversine_m(a, b) -> int:
    r, p = 6371000, math.pi / 180
    dlat, dlon = (b[0] - a[0]) * p, (b[1] - a[1]) * p
    h = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlon / 2) ** 2
    return int(2 * r * math.asin(math.sqrt(h)))


def overpass_fetch(lat: float, lon: float, radius_m: int, tag: tuple) -> list[dict]:
    q = f'[out:json][timeout:20];node["{tag[0]}"="{tag[1]}"](around:{radius_m},{lat},{lon});out;'
    req = urllib.request.Request(
        "https://overpass-api.de/api/interpreter",
        data=urllib.parse.urlencode({"data": q}).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.load(resp).get("elements", [])


def _readiness(profile: dict) -> list[ReadinessStep]:
    steps = []
    for s in json.loads((DATA / "readiness_steps.json").read_text()):
        cond = s.get("applies_if", {})
        if any(profile.get(k) not in v for k, v in cond.items()):
            continue
        verified = bool(s.get("source_url") and s.get("retrieved_at"))
        steps.append(ReadinessStep(
            step_id=s["step_id"], action=s["action"],
            state="confirmed" if verified else "needs_review",
            source_url=s.get("source_url"), retrieved_at=s.get("retrieved_at"),
            institution=s.get("institution")))
    return steps


def _density(n: int) -> str:
    return "low" if n <= 2 else "medium" if n <= 6 else "high"


def enrich(profile: dict, radius_m: int = 2000,
           fetch: Callable = overpass_fetch) -> EnrichResult:
    warnings: list[str] = []
    readiness = _readiness(profile)
    if any(s.state == "needs_review" for s in readiness):
        warnings.append("Some readiness steps are unverified; check with the issuing authority.")

    competitors: list[Competitor] = []
    summary: Optional[CompetitorSummary] = None
    sector = (profile.get("sector") or "").lower()
    centre = DISTRICT_CENTRES.get((profile.get("district") or "").lower())
    if sector not in CATEGORY_TAGS or centre is None:
        warnings.append("Competitor lookup unavailable for this sector or district (pilot scope).")
    else:
        try:
            for el in fetch(centre[0], centre[1], radius_m, CATEGORY_TAGS[sector]):
                coord = (el["lat"], el["lon"])
                competitors.append(Competitor(
                    name=el.get("tags", {}).get("name", "Unnamed"), category=sector,
                    lat=coord[0], lon=coord[1], distance_m=_haversine_m(centre, coord),
                    source_url=OSM_SOURCE))
            competitors.sort(key=lambda c: c.distance_m)
            summary = CompetitorSummary(
                radius_m=radius_m, observed_count=len(competitors),
                density_level=_density(len(competitors)),
                note="Counts cover observed OpenStreetMap records only, not total market size.")
            warnings.append("Coverage is incomplete; OpenStreetMap data may be missing or outdated.")
        except Exception:
            warnings.append("Competitor data temporarily unavailable.")
    return EnrichResult(readiness=readiness, competitors=competitors,
                        competitor_summary=summary, warnings=warnings)


def snapshot_fetch(csv_path):
    """Offline fallback: serve a saved OSM snapshot (see tools/osm_snapshot.py).
    Snapshot is per sector; results are cached data and must be shown as such."""
    import csv
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    def _fetch(lat, lon, radius_m, tag):
        return [{"lat": float(r["lat"]), "lon": float(r["lon"]), "tags": {"name": r["name"] or "Unnamed"}}
                for r in rows
                if _haversine_m((lat, lon), (float(r["lat"]), float(r["lon"]))) <= radius_m]
    return _fetch
