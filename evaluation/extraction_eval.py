"""Requirement extraction F1 (module 3). Files: {doc_id: [[field, operator, value], ...]}"""
import json
from metrics import prf1


def evaluate(gold_path, pred_path):
    gold = json.load(open(gold_path, encoding="utf-8"))
    pred = json.load(open(pred_path, encoding="utf-8"))
    tp = pp = gg = 0
    for doc, rules in gold.items():
        r = prf1([tuple(x) for x in pred.get(doc, [])], [tuple(x) for x in rules])
        tp, pp, gg = tp + r["tp"], pp + r["predicted"], gg + r["gold"]
    p = tp / pp if pp else 0.0
    rec = tp / gg if gg else 0.0
    f1 = 2 * p * rec / (p + rec) if p + rec else 0.0
    extra_docs = sorted(set(pred) - set(gold))
    rows = [("extraction_precision", p, gg), ("extraction_recall", rec, gg), ("extraction_f1", f1, gg)]
    return rows, {"docs": len(gold), "extra_docs_ignored": extra_docs}
