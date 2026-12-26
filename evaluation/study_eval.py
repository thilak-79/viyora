"""time_study.csv: participant,task_id,method(manual|viyora),minutes,answer_correct(1/0)
citation_audit.csv: claim_id,supported(1/0),auditor"""
import csv
from metrics import time_saving, citation_validity


def evaluate_time(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    by = {"manual": [], "viyora": []}
    ok = {"manual": [], "viyora": []}
    for r in rows:
        by[r["method"]].append(float(r["minutes"]))
        ok[r["method"]].append(int(r["answer_correct"]) == 1)
    ts = time_saving(by["manual"], by["viyora"])
    out = [("manual_median_minutes", ts["manual_median"], ts["n_manual"]),
           ("viyora_median_minutes", ts["viyora_median"], ts["n_viyora"]),
           ("time_saving_pct", ts["saving_pct"], ts["n_viyora"])]
    for m in ("manual", "viyora"):
        out.append((f"{m}_correct_rate", sum(ok[m]) / len(ok[m]) if ok[m] else 0.0, len(ok[m])))
    return out, ts


def evaluate_citations(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    done = [r for r in rows if r["supported"].strip() and r["auditor"].strip()]
    if len(done) < len(rows):
        print(f"citation audit: skipped {len(rows) - len(done)} unaudited claims")
    if not done:
        return []
    v = citation_validity([int(r["supported"]) == 1 for r in done])
    return [("citation_validity", v, len(done))]
