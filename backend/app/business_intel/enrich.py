"""Module 5: enrich(profile) -> readiness steps + competitor context.
Never invents sources: unverified steps stay needs_review, no data -> warning."""
import json, math, time, urllib.error, urllib.parse, urllib.request
import os
from pathlib import Path
from typing import Callable, Optional
from .net import urlopen
from .schemas import Competitor, CompetitorSummary, EnrichResult, ReadinessStep

DATA = Path(__file__).parent / "data"
RETRY_WAIT_S = 5
OSM_SOURCE = "https://www.openstreetmap.org/copyright"
CATEGORY_TAGS = {  # Viyora category -> [(OSM key, value pattern)]
    "bakery": [("shop", "bakery")],
    "grocery": [("shop", "supermarket|convenience")],
    "tailoring": [("craft", "tailor|dressmaker"), ("shop", "tailor")],
}
DISTRICT_CENTRES = {"kandy": (7.2906, 80.6337)}  # approximate, pilot only


def _haversine_m(a, b) -> int:
    r, p = 6371000, math.pi / 180
    dlat, dlon = (b[0] - a[0]) * p, (b[1] - a[1]) * p
    h = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlon / 2) ** 2
    return int(2 * r * math.asin(math.sqrt(h)))


def overpass_fetch(lat: float, lon: float, radius_m: int, tags: list) -> list[dict]:
    """Nodes, ways and relations (shops are often mapped as buildings)."""
    parts = "".join(f'nwr["{k}"~"^({v})$"](around:{radius_m},{lat},{lon});' for k, v in tags)
    q = f"[out:json][timeout:20];({parts});out center;"
    endpoint = os.getenv(
        "VIYORA_OVERPASS_URL",
        "https://overpass-api.de/api/interpreter",
    )

    req = urllib.request.Request(
        endpoint,
        data=urllib.parse.urlencode({"data": q}).encode(),
        method="POST",
        headers={
            "User-Agent": "Viyora-student-project/0.1"
        },
    )
    for attempt in (1, 2):  # one retry when the public server is busy
        try:
            with urlopen(req, timeout=25) as resp:
                body = json.load(resp)
            break
        except urllib.error.HTTPError as err:
            if attempt == 2 or err.code not in (429, 502, 503, 504):
                raise
            time.sleep(RETRY_WAIT_S)
    if "runtime error" in body.get("remark", ""):
        raise RuntimeError(body["remark"])  # never report a failed query as zero competitors
    out = []
    for el in body.get("elements", []):
        pos = el if "lat" in el else el.get("center")
        if pos:
            out.append({"id": f"{el.get('type', 'node')}/{el.get('id', '')}",
                        "lat": pos["lat"], "lon": pos["lon"], "tags": el.get("tags", {})})
    return out


def _norm(value):
    return value.strip().lower() if isinstance(value, str) else value


def _readiness(profile: dict) -> list[ReadinessStep]:
    steps = []
    for s in json.loads((DATA / "readiness_steps.json").read_text(encoding="utf-8")):
        cond = s.get("applies_if", {})
        if any(_norm(profile.get(k)) not in v for k, v in cond.items()):
            continue
        verified = bool(s.get("verified") and s.get("source_url") and s.get("retrieved_at"))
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
