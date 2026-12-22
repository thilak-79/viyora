"""Eligibility evaluation. Usage:
python run_eval.py --gold data/gold_cases.csv --pred data/predictions.json --split holdout
Only cases with an independent reviewer filled in are scored."""
import argparse, csv, json
from pathlib import Path
from metrics import accuracy_and_confusion
from charts import confusion_chart, targets_chart

TARGET_ACCURACY = 0.90  # proposal target, not a result


def load_cases(gold_path, split):
    with open(gold_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    usable = [r for r in rows if r["split"] == split and r["reviewer"].strip()]
    return usable, len(rows) - len(usable)


def evaluate(gold_path, pred_path, split):
    cases, skipped = load_cases(gold_path, split)
    with open(pred_path, encoding="utf-8") as f:
        preds = {p["case_id"]: p["predicted_status"] for p in json.load(f)}
    missing = [c["case_id"] for c in cases if c["case_id"] not in preds]
    cases = [c for c in cases if c["case_id"] in preds]
    res = accuracy_and_confusion([c["expected_status"] for c in cases],
                                 [preds[c["case_id"]] for c in cases])
    return res, skipped, missing


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--split", default="holdout", choices=["dev", "holdout"])
    ap.add_argument("--out", default="results")
    a = ap.parse_args(argv)
    res, skipped, missing = evaluate(a.gold, a.pred, a.split)
    out = Path(a.out); out.mkdir(exist_ok=True)
    with open(out / "metrics.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["metric", "value", "n", "split"])
        w.writerow(["eligibility_accuracy", round(res["accuracy"], 4), res["n"], a.split])
    confusion_chart(res, out / "confusion_matrix.png")
    targets_chart({"Eligibility accuracy": res["accuracy"]},
                  {"Eligibility accuracy": TARGET_ACCURACY}, out / "targets.png")
    print(f"{a.split}: n={res['n']} accuracy={res['accuracy']:.2%} "
          f"skipped(unreviewed/other split)={skipped} no_prediction={len(missing)}")
    return res


if __name__ == "__main__":
    main()
