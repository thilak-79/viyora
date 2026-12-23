import csv, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT / "backend"))
import fetch_source, make_case_matrix, osm_snapshot
from app.business_intel.enrich import enrich, snapshot_fetch


class Page(BaseHTTPRequestHandler):
    body = b"<html>official guidance v1</html>"
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
        self.wfile.write(Page.body)


def _serve():
    srv = HTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_fetch_source_hashes_dedupes_versions(tmp_path):
    srv = _serve(); url = f"http://127.0.0.1:{srv.server_port}/x"
    m, raw = tmp_path / "m.csv", tmp_path / "raw"
    sid, added = fetch_source.fetch(url, raw, m, "Pub", "T", "readiness", "rs")
    assert sid == "rs_001" and added and (raw / "rs_001.html").exists()
    assert fetch_source.fetch(url, raw, m, "Pub", "T", "readiness", "rs") == ("rs_001", False)
    Page.body = b"<html>changed</html>"
    sid2, added2 = fetch_source.fetch(url, raw, m, "Pub", "T", "readiness", "rs")
    srv.shutdown(); Page.body = b"<html>official guidance v1</html>"
    rows = list(csv.DictReader(open(m)))
    assert sid2 == "rs_002" and added2 and "new version" in rows[1]["notes"]
    assert rows[0]["validation_state"] == "unverified"


def test_fetch_source_rejects_non_http(tmp_path):
    try:
        fetch_source.fetch("file:///etc/passwd", tmp_path, tmp_path / "m.csv", "p", "t", "readiness", "rs")
        assert False
    except ValueError:
        pass


def test_case_matrix_complete_blank_labels_stable_split(tmp_path):
    rows = make_case_matrix.build(make_case_matrix.DEFAULT_FIELDS)
    assert len(rows) == 27 and all(r["expected_status"] == "" and r["reviewer"] == "" for r in rows)
    assert any('"registered": null' in r["profile_json"] for r in rows)
    assert {r["case_id"]: r["split"] for r in rows} == {r["case_id"]: r["split"] for r in make_case_matrix.build(make_case_matrix.DEFAULT_FIELDS)}
    assert 0 < sum(r["split"] == "holdout" for r in rows) < 27


def test_osm_snapshot_roundtrip_into_enrich(tmp_path):
    fake = lambda lat, lon, r, tag: [{"id": 1, "lat": 7.2910, "lon": 80.6340, "tags": {"name": "A"}},
                                     {"id": 2, "lat": 7.5000, "lon": 80.9000, "tags": {}}]
    out = tmp_path / "s.csv"
    assert osm_snapshot.snapshot("bakery", "Kandy", 3000, out, fetch=fake) == 2
    r = enrich({"sector": "bakery", "district": "Kandy"}, radius_m=2000, fetch=snapshot_fetch(out))
    assert len(r.competitors) == 1 and r.competitors[0].name == "A"  # far record filtered by radius


def test_case_matrix_will_not_overwrite_labels(tmp_path):
    out = tmp_path / "g.csv"
    out.write_text("my labels", encoding="utf-8")
    try:
        make_case_matrix.main(["--out", str(out)])
        assert False
    except SystemExit:
        pass
    assert out.read_text(encoding="utf-8") == "my labels"
