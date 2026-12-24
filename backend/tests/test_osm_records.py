import csv, sys
from pathlib import Path
from app.business_intel import enrich as core, service

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import osm_snapshot

A = {"id": "node/1", "lat": 7.2910, "lon": 80.6340, "tags": {"name": "A Bakery", "shop": "bakery"}}
A_BUILDING = {"id": "way/2", "lat": 7.29101, "lon": 80.63401, "tags": {"name": "a  bakery", "shop": "bakery"}}
UNNAMED = {"id": "node/3", "lat": 7.2910, "lon": 80.6340, "tags": {"shop": "bakery"}}
CLOSED = {"id": "node/4", "lat": 7.2912, "lon": 80.6342, "tags": {"name": "Old", "shop": "bakery", "disused": "yes"}}
FAR = {"id": "node/5", "lat": 7.3300, "lon": 80.6340, "tags": {"name": "Far", "shop": "bakery"}}


def data(result):
    return result.model_dump(mode="json") if hasattr(result, "model_dump") else result


def test_record_urls():
    assert core.record_url("way/2") == "https://www.openstreetmap.org/way/2"
    assert core.record_url("1") == core.record_url("") == core.OSM_SOURCE


def test_duplicates_and_inactive_removed():
    kept, inactive, repeats = core.clean_elements([A, A, A_BUILDING, UNNAMED, CLOSED])
    assert sorted(e["id"] for e in kept) == ["node/1", "node/3"] and (inactive, repeats) == (1, 2)


def test_snapshot_keeps_ids_through_the_fallback(tmp_path):
    wanted = core.CATEGORY_TAGS["bakery"]
    rows = osm_snapshot.select([A, A_BUILDING, FAR], core.DISTRICT_CENTRES["kandy"], 2000, wanted)
    assert osm_snapshot.write("bakery", rows, tmp_path / "osm_kandy_bakery.csv", "2026-12-23") == (1, 0, 1)
    with open(tmp_path / "osm_kandy_bakery.csv", encoding="utf-8") as f:
        assert next(csv.DictReader(f))["matched_tag"] == "shop=bakery"

    def down(*a):
        raise OSError("offline")

    out = data(service.enrich({"sector": "bakery", "district": "Kandy"}, fetch=down, snapshot_dir=tmp_path))
    assert out["competitors"][0]["source_url"] == "https://www.openstreetmap.org/node/1"
    assert any("2026-12-23" in w for w in out["warnings"]) and any("OpenStreetMap contributors" in w for w in out["warnings"])


def test_zero_records_is_not_called_no_competitors():
    out = data(service.enrich({"sector": "bakery", "district": "Kandy"}, fetch=lambda *a: [], snapshot_dir="nowhere"))
    assert any("does not mean" in w for w in out["warnings"])


def test_empty_snapshot_reports_zero_observed_not_unavailable(tmp_path):
    osm_snapshot.write("tailoring", [], tmp_path / "osm_kandy_tailoring.csv", "2026-12-23")

    def down(*a):
        raise OSError("offline")

    out = data(service.enrich({"sector": "tailoring", "district": "Kandy"}, fetch=down, snapshot_dir=tmp_path))
    text = " ".join(out["warnings"])
    assert out["competitors"] == [] and "does not mean" in text and "2026-12-23" in text
    assert "temporarily unavailable" not in text
