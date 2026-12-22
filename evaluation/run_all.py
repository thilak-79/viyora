"""One command, all available evaluations. Usage:
python run_all.py --data data/sample --out results   (sample fixtures)
python run_all.py --data data --out results          (real data)
Skips any evaluation whose input file is missing and says so."""
import argparse, csv
from pathlib import Path
from math import ceil
from statistics import median
import run_eval, extraction_eval, retrieval_eval, study_eval
from metrics import reliability
from charts import confusion_chart, targets_chart, retrieval_chart, time_chart

TARGETS = {"eligibility_accuracy": 0.90, "extraction_f1": 0.85}  # proposal targets, not results


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/sample")
    ap.add_argument("--out", default="results")
    ap.add_argument("--split", default="holdout")
    a = ap.parse_args(argv)
    d, out = Path(a.data), Path(a.out)
    out.mkdir(exist_ok=True)
    rows, skipped, measured, targets = [], [], {}, {}

    def has(*names):
        ok = all((d / n).exists() for n in names)
        if not ok:
            skipped.append(" + ".join(names))
        return ok

    if has("gold_cases.csv", "predictions.json"):
        res, unrev, missing = run_eval.evaluate(d / "gold_cases.csv", d / "predictions.json", a.split)
        rows.append(("eligibility_accuracy", res["accuracy"], res["n"]))
        confusion_chart(res, out / "confusion_matrix.png")
    if has("extraction_gold.json", "extraction_pred.json"):
        r, _ = extraction_eval.evaluate(d / "extraction_gold.json", d / "extraction_pred.json")
        rows += r
    if has("retrieval_queries.json", "retrieval_runs.json"):
        r, table = retrieval_eval.evaluate(d / "retrieval_queries.json", d / "retrieval_runs.json")
        rows += r
        retrieval_chart(table, out / "retrieval_recall.png")
    if has("time_study.csv"):
        r, ts = study_eval.evaluate_time(d / "time_study.csv")
        rows += r
        time_chart(ts, out / "time_comparison.png")
    if has("citation_audit.csv"):
        rows += study_eval.evaluate_citations(d / "citation_audit.csv")
    if has("run_log.csv"):
        log = list(csv.DictReader(open(d / "run_log.csv", newline="")))
        rel = reliability([r["state"] for r in log])
        lat = sorted(float(r["latency_s"]) for r in log)
        rows += [("run_success_rate", rel["success_rate"], rel["n"]),
                 ("latency_median_s", median(lat), len(lat)),
                 ("latency_p95_s", lat[max(0, ceil(0.95 * len(lat)) - 1)], len(lat))]

    for name, val, _ in rows:
        if name in TARGETS:
            measured[name], targets[name] = val, TARGETS[name]
    if measured:
        targets_chart(measured, targets, out / "targets.png")
    with open(out / "metrics_all.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["metric", "value", "n", "proposal_target"])
        for name, val, n in rows:
            w.writerow([name, round(val, 4), n, TARGETS.get(name, "")])
    print(f"{len(rows)} metrics written to {out / 'metrics_all.csv'}")
    if skipped:
        print("Skipped (input missing): " + "; ".join(skipped))
    return rows


if __name__ == "__main__":
    main()
