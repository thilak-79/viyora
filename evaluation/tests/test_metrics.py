import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from metrics import (prf1, accuracy_and_confusion, recall_at_k, mrr,
                     citation_validity, time_saving, reliability)
import run_eval

HERE = Path(__file__).resolve().parents[1]


def test_prf1_normalizes_and_scores():
    pred = [("Registered", "EQ", True), ("capital", "gte", 100)]
    gold = [("registered", "eq", "true"), ("years", "gte", 2)]
    r = prf1(pred, gold)
    assert r["tp"] == 1 and r["precision"] == 0.5 and r["recall"] == 0.5 and r["f1"] == 0.5


def test_prf1_empty_safe():
    assert prf1([], [])["f1"] == 0.0


def test_accuracy_confusion():
    r = accuracy_and_confusion(
        ["potentially_eligible", "closed", "closed"],
        ["potentially_eligible", "closed", "potentially_eligible"])
    assert round(r["accuracy"], 3) == 0.667
    assert r["matrix"][3][0] == 1 and r["matrix"][3][3] == 1


def test_recall_and_mrr():
    res = [(["a", "b", "c"], ["b"]), (["x", "y"], ["z"])]
    assert recall_at_k(res, 2) == 0.5 and recall_at_k(res, 1) == 0.0
    assert mrr(res) == 0.25


def test_other_metrics():
    assert citation_validity([True, True, False, True]) == 0.75
    t = time_saving([60, 90, 120], [10, 20, 30])
    assert t["manual_median"] == 90 and round(t["saving_pct"], 1) == 77.8
    assert reliability(["completed", "partial", "completed", "failed"])["success_rate"] == 0.5


def test_runner_skips_unreviewed_and_writes_outputs(tmp_path):
    res = run_eval.main(["--gold", str(HERE / "data/sample/gold_cases.csv"),
                         "--pred", str(HERE / "data/sample/predictions.json"),
                         "--split", "holdout", "--out", str(tmp_path)])
    assert res["n"] == 3  # C004 has no reviewer
    assert (tmp_path / "metrics.csv").exists() and (tmp_path / "confusion_matrix.png").exists()
