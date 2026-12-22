import sys, json, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extraction_eval, retrieval_eval, study_eval, robustness, export_predictions, run_all

S = Path(__file__).resolve().parents[1] / "data" / "sample"


def test_extraction_micro_scores():
    rows, info = extraction_eval.evaluate(S / "extraction_gold.json", S / "extraction_pred.json")
    d = {n: v for n, v, _ in rows}
    # tp=4, predicted=6? -> doc1:2 pred, doc2:3 pred => 5 predicted, gold 5, tp 4
    assert round(d["extraction_precision"], 3) == 0.8 and round(d["extraction_recall"], 3) == 0.8


def test_retrieval_hybrid_beats_keyword_on_fixture():
    rows, table = retrieval_eval.evaluate(S / "retrieval_queries.json", S / "retrieval_runs.json")
    assert table["hybrid"][1] > table["keyword"][1]


def test_study_metrics():
    rows, ts = study_eval.evaluate_time(S / "time_study.csv")
    d = {n: v for n, v, _ in rows}
    assert d["manual_median_minutes"] == 75 and d["viyora_median_minutes"] == 12
    assert study_eval.evaluate_citations(S / "citation_audit.csv")[0][1] == 0.75


def test_robustness_checks():
    rules = [{"rule_id": "r1", "field": "registered"}]
    assert robustness.null_coercion_violations({"registered": None}, rules,
            [{"rule_id": "r1", "status": "fail"}]) == ["r1"]
    assert robustness.null_coercion_violations({"registered": None}, rules,
            [{"rule_id": "r1", "status": "unknown"}]) == []
    assert robustness.dangling_evidence([{"evidence_ids": ["ev1", "ev9"]}], ["ev1"]) == ["ev9"]
    assert robustness.expired_marked_active(
        [{"opportunity_id": "t1", "state": "active", "deadline_at": "2020-01-01T00:00:00Z"}]) == ["t1"]
    assert robustness.conflicts_not_flagged([{"rule_id": "r2", "status": "pass"}], {"r2"}) == ["r2"]


class FakeApi(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self._send({"profile_id": "p1"} if self.path.endswith("profiles") else {"run_id": "r1"})
    def do_GET(self):
        self._send({"state": "completed", "results": [
            {"opportunity_id": "loan_demo_001", "status": "potentially_ineligible"}]})


def test_exporter_against_fake_api(tmp_path):
    srv = HTTPServer(("127.0.0.1", 0), FakeApi)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    res = export_predictions.main([
        "--gold", str(S / "gold_cases.csv"), "--base-url", f"http://127.0.0.1:{srv.server_port}",
        "--out-pred", str(tmp_path / "p.json"), "--out-log", str(tmp_path / "l.csv")])
    srv.shutdown()
    by = {r["case_id"]: r for r in res}
    assert by["C001"]["predicted_status"] == "potentially_ineligible" and by["C001"]["state"] == "completed"
    assert by["C004"]["predicted_status"] == "no_result"  # candidate not in results
    assert (tmp_path / "p.json").exists() and (tmp_path / "l.csv").exists()


def test_exporter_unreachable_api_is_error(tmp_path):
    res = export_predictions.main(["--gold", str(S / "gold_cases.csv"), "--base-url", "http://127.0.0.1:9",
                                   "--out-pred", str(tmp_path / "p.json"), "--out-log", str(tmp_path / "l.csv")])
    assert all(r["state"] == "error" and r["predicted_status"] == "no_result" for r in res)


def test_run_all_writes_everything(tmp_path):
    rows = run_all.main(["--data", str(S), "--out", str(tmp_path)])
    names = {n for n, _, _ in rows}
    assert {"eligibility_accuracy", "extraction_f1", "recall_at_3_hybrid", "time_saving_pct",
            "citation_validity", "run_success_rate", "latency_p95_s"} <= names
    for f in ("metrics_all.csv", "confusion_matrix.png", "retrieval_recall.png",
              "time_comparison.png", "targets.png"):
        assert (tmp_path / f).exists()


def test_run_all_skips_missing_inputs(tmp_path):
    empty = tmp_path / "empty"; empty.mkdir()
    assert run_all.main(["--data", str(empty), "--out", str(tmp_path / "o")]) == []
