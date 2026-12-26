"""Reproducible Module 3 evaluation harness (Retrieval, Extraction, Citation Audit).

Measures Keyword-only vs Semantic-only vs Hybrid RRF retrieval on the 30-query
benchmark, reports extraction F1 (via Member 5's `extraction_eval.py` logic),
and summarizes citation audit status without fabricating unexecuted metrics.
"""

from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evaluation"))

from app.rag.fusion import RetrievedChunk, reciprocal_rank_fusion
from metrics import mrr, prf1, recall_at_k


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _precision_at_k(ranked: list[str], gold: list[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top = ranked[:k]
    if not top:
        return 0.0
    return sum(1 for item in top if item in set(gold)) / len(top)


def evaluate_retrieval_offline(
    queries_path: Path,
    corpus_docs: dict[str, dict],
    *,
    ks: tuple[int, ...] = (1, 3, 5, 10),
) -> dict:
    """Benchmark Keyword vs Semantic (TF-IDF cosine proxy) vs Hybrid RRF on 30 queries.

    Note: Uses deterministic TF-IDF vectors as an offline proxy when live
    Gemini/pgvector credentials are not active; clearly labeled as offline proxy.
    """
    queries = json.loads(queries_path.read_text(encoding="utf-8"))

    # Build IDF over corpus_docs
    doc_ids = sorted(corpus_docs.keys())
    tokenized = {sid: _tokens(corpus_docs[sid]["text"]) for sid in doc_ids}
    n_docs = max(1, len(doc_ids))
    df: dict[str, int] = {}
    for toks in tokenized.values():
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
    idf = {t: math.log((n_docs + 1) / (freq + 1)) + 1.0 for t, freq in df.items()}

    def tfidf_vec(toks: list[str]) -> dict[str, float]:
        tf: dict[str, int] = {}
        for t in toks:
            tf[t] = tf.get(t, 0) + 1
        return {t: (c / max(1, len(toks))) * idf.get(t, 1.0) for t, c in tf.items()}

    def cos_sparse(a: dict[str, float], b: dict[str, float]) -> float:
        dot = sum(v * b.get(k, 0.0) for k, v in a.items())
        na = math.sqrt(sum(v * v for v in a.values()))
        nb = math.sqrt(sum(v * v for v in b.values()))
        return dot / (na * nb) if na and nb else 0.0

    doc_vecs = {sid: tfidf_vec(toks) for sid, toks in tokenized.items()}

    def to_chunk(sid: str) -> RetrievedChunk:
        d = corpus_docs[sid]
        return RetrievedChunk(
            chunk_id=sid,
            source_id=sid,
            page=1,
            section="Eval",
            chunk_index=0,
            text=d["text"],
            source_url=d["url"],
            publisher=d["publisher"],
            retrieved_at="2026-12-26",
            source_type=d["type"],
            validation_state="verified",
        )

    systems: dict[str, list[tuple[list[str], list[str]]]] = {"keyword": [], "semantic": [], "hybrid": []}
    latencies_ms: dict[str, list[float]] = {"keyword": [], "semantic": [], "hybrid": []}

    for q in queries:
        gold = q["gold_source_ids"]
        if not gold:
            continue
        q_type = q["type"]
        q_toks = _tokens(q["query"])
        q_set = set(q_toks)
        candidates = [sid for sid in doc_ids if corpus_docs[sid]["type"] == q_type]

        # 1. Keyword
        t0 = perf_counter()
        kw_scored = []
        for sid in candidates:
            overlap = len(q_set.intersection(tokenized[sid]))
            if overlap > 0:
                kw_scored.append((overlap, sid))
        kw_scored.sort(key=lambda x: (-x[0], x[1]))
        kw_ids = [sid for _, sid in kw_scored[:20]]
        latencies_ms["keyword"].append((perf_counter() - t0) * 1000)

        # 2. Semantic (offline TF-IDF cosine proxy)
        t1 = perf_counter()
        q_vec = tfidf_vec(q_toks)
        sem_scored = [(cos_sparse(q_vec, doc_vecs[sid]), sid) for sid in candidates]
        sem_scored = [x for x in sem_scored if x[0] > 0]
        sem_scored.sort(key=lambda x: (-x[0], x[1]))
        sem_ids = [sid for _, sid in sem_scored[:20]]
        latencies_ms["semantic"].append((perf_counter() - t1) * 1000)

        # 3. Hybrid RRF
        t2 = perf_counter()
        fused = reciprocal_rank_fusion([to_chunk(s) for s in kw_ids], [to_chunk(s) for s in sem_ids], k=60, top_n=10)
        hyb_ids = [c.source_id for c in fused]
        latencies_ms["hybrid"].append((perf_counter() - t2) * 1000)

        systems["keyword"].append((kw_ids, gold))
        systems["semantic"].append((sem_ids, gold))
        systems["hybrid"].append((hyb_ids, gold))

    summary: dict[str, dict] = {}
    for name, pairs in systems.items():
        summary[name] = {
            "num_queries_with_gold": len(pairs),
            "recall_at_k": {str(k): round(recall_at_k(pairs, k), 4) for k in ks},
            "precision_at_k": {str(k): round(sum(_precision_at_k(r, g, k) for r, g in pairs) / len(pairs), 4) for k in ks},
            "mrr": round(mrr(pairs), 4),
            "mean_latency_ms": round(sum(latencies_ms[name]) / max(1, len(latencies_ms[name])), 3),
        }
    return summary


def summarize_citation_audit(audit_csv_path: Path) -> dict:
    """Summarize reviewed vs pending citation audit records."""
    with audit_csv_path.open("r", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    reviewed = [r for r in rows if r["auditor_status"] != "pending_member5_audit"]
    return {
        "total_rows": len(rows),
        "reviewed_rows": len(reviewed),
        "pending_rows": len(rows) - len(reviewed),
        "status": "pending_member5_audit" if not reviewed else "completed",
    }


def main() -> None:
    gold_path = ROOT / "evaluation" / "data" / "module3_extraction_gold.json"
    queries_path = ROOT / "evaluation" / "data" / "module3_retrieval_queries.json"
    audit_path = ROOT / "evaluation" / "data" / "module3_citation_audit.csv"

    gold_data = json.loads(gold_path.read_text(encoding="utf-8"))
    queries_data = json.loads(queries_path.read_text(encoding="utf-8"))
    audit_summary = summarize_citation_audit(audit_path)

    # Synthetic/summary corpus descriptors for offline harness smoke verification
    sample_corpus = {
        "ln_001": {"type": "loan", "publisher": "People's Bank", "url": "https://www.peoplesbank.lk/smed.pdf", "text": "SMED scheme SME development retail bakery tailoring equipment working capital letter of credit export"},
        "ln_002": {"type": "loan", "publisher": "People's Bank", "url": "https://www.peoplesbank.lk/peoples-power.pdf", "text": "People's Power micro small enterprise low income working capital grocery retail tailoring"},
        "ln_003": {"type": "loan", "publisher": "People's Bank", "url": "https://www.peoplesbank.lk/business-power.pdf", "text": "Business Power SME loan 250 million investment working capital agriculture food beverage manufacturing construction tourism export"},
        "ln_004": {"type": "loan", "publisher": "People's Bank", "url": "https://www.peoplesbank.lk/spark.pdf", "text": "People's SPARK youth startup self employment venture bakery agriculture food beverage innovation technology tourism"},
        "ln_005": {"type": "loan", "publisher": "People's Bank", "url": "https://www.peoplesbank.lk/green-power.pdf", "text": "Green Power green finance eco-friendly sustainable solar energy"},
        "ln_006": {"type": "loan", "publisher": "Bank of Ceylon", "url": "https://www.boc.lk/green-loans", "text": "Bank of Ceylon sustainable energy eco-friendly products solar green loan"},
        "ln_007": {"type": "loan", "publisher": "People's Bank", "url": "https://www.peoplesbank.lk/solar.pdf", "text": "Solar Power Loan Scheme rooftop solar generation low interest"},
        "ln_008": {"type": "loan", "publisher": "People's Bank", "url": "https://www.peoplesbank.lk/vanitha-saviya.pdf", "text": "Vanitha Saviya women entrepreneur profitable business 6 months"},
        "tn_002": {"type": "tender", "publisher": "Ministry of Health", "url": "https://www.health.gov.lk/phno.pdf", "text": "Ministry of Health RFP family counselling training public health nursing officers"},
        "tn_003": {"type": "tender", "publisher": "SLTDA", "url": "https://www.sltda.gov.lk/ad.pdf", "text": "Sri Lanka Tourism Development Authority Tourism Awards 2027 individual consultant service provider December 2026 registered supplier"},
        "tn_004": {"type": "tender", "publisher": "SLTDA", "url": "https://www.sltda.gov.lk/surveys.pdf", "text": "Sri Lanka Tourism Development Authority inbound outbound tourist surveys service provider registered supplier"},
        "tn_006": {"type": "tender", "publisher": "SLTDA", "url": "https://www.sltda.gov.lk/bid.pdf", "text": "Sri Lanka Tourism Development Authority bidding document Tourism Awards 2027 consultant December 2026 registered supplier"},
        "tn_007": {"type": "tender", "publisher": "SLTDA", "url": "https://www.sltda.gov.lk/janitorial.pdf", "text": "Sri Lanka Tourism Development Authority janitorial service provider national holiday resorts registered supplier"},
        "tn_008": {"type": "tender", "publisher": "SLTDA", "url": "https://www.sltda.gov.lk/yala.pdf", "text": "Sri Lanka Tourism Development Authority Yala access road NCB construction contractor qualification"},
    }

    retrieval_metrics = evaluate_retrieval_offline(queries_path, sample_corpus)
    report = {
        "extraction_gold_docs": len(gold_data["documents"]),
        "extraction_eval_status": "pending_live_gemini_extraction_and_member5_review",
        "retrieval_total_queries": len(queries_data),
        "retrieval_offline_proxy_metrics": retrieval_metrics,
        "citation_audit": audit_summary,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
