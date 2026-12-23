"""Pure metric functions for Viyora evaluation. No I/O, easy to unit test."""
from collections import Counter
from statistics import median

STATUSES = ["potentially_eligible", "potentially_ineligible",
            "insufficient_information", "closed"]


def _norm(rule):
    f, op, val = rule
    return (str(f).lower(), str(op).lower(), str(val).strip().lower())


def prf1(predicted, gold):
    """Requirement extraction: compare normalized (field, operator, value) tuples."""
    p, g = {_norm(r) for r in predicted}, {_norm(r) for r in gold}
    tp = len(p & g)
    prec = tp / len(p) if p else 0.0
    rec = tp / len(g) if g else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": prec, "recall": rec, "f1": f1, "tp": tp,
            "predicted": len(p), "gold": len(g)}


def accuracy_and_confusion(expected, predicted, labels=STATUSES):
    """Eligibility classification: accuracy plus confusion matrix (rows=expected)."""
    assert len(expected) == len(predicted), "length mismatch"
    idx = {l: i for i, l in enumerate(labels)}
    matrix = [[0] * len(labels) for _ in labels]
    correct = 0
    for e, p in zip(expected, predicted):
        if e in idx and p in idx:
            matrix[idx[e]][idx[p]] += 1
        correct += e == p
    n = len(expected)
    return {"accuracy": correct / n if n else 0.0, "n": n,
            "labels": labels, "matrix": matrix,
            "per_class_support": dict(Counter(expected))}


def recall_at_k(results, k):
    """results: list of (retrieved_ids_in_rank_order, gold_ids). Hit if any gold in top k."""
    if not results:
        return 0.0
    hits = sum(1 for retrieved, gold in results if set(retrieved[:k]) & set(gold))
    return hits / len(results)


def mrr(results):
    total = 0.0
    for retrieved, gold in results:
        for rank, rid in enumerate(retrieved, 1):
            if rid in gold:
                total += 1 / rank
                break
    return total / len(results) if results else 0.0


def citation_validity(checks):
    """checks: list of bool, True if cited source supports the claim (manual audit)."""
    return sum(checks) / len(checks) if checks else 0.0


def time_saving(manual_minutes, viyora_minutes):
    """Median durations from matched tasks; report n alongside."""
    mm, vm = median(manual_minutes), median(viyora_minutes)
    return {"manual_median": mm, "viyora_median": vm,
            "saving_pct": (mm - vm) / mm * 100 if mm else 0.0,
            "n_manual": len(manual_minutes), "n_viyora": len(viyora_minutes)}


def reliability(states):
    """states: run states such as completed/partial/failed."""
    c = Counter(states)
    n = len(states)
    return {"n": n, "success_rate": c["completed"] / n if n else 0.0, "counts": dict(c)}
