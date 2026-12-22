from scripts.evaluate_workflow import evaluate

def test_synthetic_benchmark():
    report = evaluate()
    assert report["count"] >= 6
    assert report["passed"] == report["count"], report
    assert report["synthetic"] and not report["external_services"]
