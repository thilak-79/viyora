"""Retrieval Recall@k and MRR per system (e.g. keyword vs hybrid).
queries: [{"query_id": "q1", "gold_ids": ["chunk_7"]}]
runs: {"keyword": {"q1": ["chunk_2", "chunk_7"]}, "hybrid": {...}}"""
import json
from metrics import recall_at_k, mrr


def evaluate(queries_path, runs_path, ks=(1, 3, 5, 10)):
    gold = {q["query_id"]: q["gold_ids"] for q in json.load(open(queries_path, encoding="utf-8"))}
    runs = json.load(open(runs_path, encoding="utf-8"))
    rows, table = [], {}
    for system, ranked in runs.items():
        res = [(ranked.get(qid, []), g) for qid, g in gold.items()]
        table[system] = {k: recall_at_k(res, k) for k in ks}
        for k in ks:
            rows.append((f"recall_at_{k}_{system}", table[system][k], len(res)))
        rows.append((f"mrr_{system}", mrr(res), len(res)))
    return rows, table
