"""Adapter the captain's live mode imports: app.business_intel.service.enrich(profile).
Returns only fields allowed by the shared ContextResult contract.
A readiness step is never marked "completed": a profile answer is not proof."""
import csv, json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import enrich as core

SNAPSHOT_DIR = Path(__file__).resolve().parents[3] / "data"
SL = timezone(timedelta(hours=5, minutes=30))


def _state(step, profile) -> str:
    applies_to_registration = step.step_id.startswith("reg_")
    if step.state == "confirmed" and applies_to_registration and profile.get("registered") is False:
        return "missing"
    return "needs_review"


def _when(day):
    """'2026-12-22' -> timezone-aware timestamp (Sri Lanka time)."""
    if not day:
        return None
    d = datetime.fromisoformat(day)
    return (d if d.tzinfo else d.replace(tzinfo=SL)).isoformat()


def enrich(profile, fetch=core.overpass_fetch, snapshot_dir=SNAPSHOT_DIR) -> dict:
    p = profile.model_dump() if hasattr(profile, "model_dump") else dict(profile)
    result = core.enrich(p, fetch=fetch)
    extra, retrieved = [], datetime.now(timezone.utc).isoformat()

    sector = (p.get("sector") or "").lower()
    district = (p.get("district") or "").lower()
    if result.competitor_summary is None and sector in core.CATEGORY_TAGS and district in core.DISTRICT_CENTRES:
        snap = Path(snapshot_dir) / f"osm_{district}_{sector}.csv"
        if snap.exists():
            with open(snap, newline="", encoding="utf-8") as f:
                first = next(csv.DictReader(f), None)
            meta = snap.with_suffix(".meta.json")
            if first is None and meta.exists():
                saved = json.loads(meta.read_text(encoding="utf-8"))
                first = saved if saved.get("records") == 0 else None
            if first:
                result = core.enrich(p, fetch=core.snapshot_fetch(snap))
                retrieved = _when(first["retrieved_at"])
                extra.append(f"Live lookup failed; showing cached OpenStreetMap data saved {first['retrieved_at']}"
                             + (f" (map data dated {first['data_date']})." if first.get("data_date") else "."))

    s = result.competitor_summary
    if s:
        extra.append(f"Indicative only: {s.observed_count} observed OpenStreetMap {sector} records "
                     f"within {s.radius_m} m of the {district.title()} centre. {s.note}")

    data = {
        "readiness": [{"step_id": r.step_id, "action": r.action, "state": _state(r, p),
                       "source_url": r.source_url, "retrieved_at": _when(r.retrieved_at)}
                      for r in result.readiness],
        "competitors": [{"name": (c.name or "").strip()[:200] or "Unnamed", "category": c.category,
                         "lat": c.lat, "lon": c.lon, "source_url": c.source_url,
                         "retrieved_at": retrieved} for c in result.competitors],
        "warnings": result.warnings + extra,
    }
    try:
        from app.schemas.models import ContextResult
    except ImportError:  # shared schemas absent (module tested on its own)
        return data
    return ContextResult.model_validate(data)
