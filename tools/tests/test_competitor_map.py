import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from competitor_map import CENTRE, offset_m, summarise


def rec(lat, lon, osm_id="node/1"):
    return {"lat": str(lat), "lon": str(lon), "osm_id": osm_id}


def test_offset_directions():
    east, north = offset_m(CENTRE[0] + 0.001, CENTRE[1])
    assert east == 0 and 110 < north < 113


def test_summary_rings_and_empty():
    s = summarise([rec(*CENTRE, "way/553807202"), rec(CENTRE[0] + 0.0072, CENTRE[1])])
    assert (s["within_500m"], s["within_1000m"], s["within_2000m"], s["doubtful"]) == (1, 2, 2, 1)
    assert summarise([])["nearest_m"] == ""
