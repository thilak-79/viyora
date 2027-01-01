# Module 3 — Test & Evaluation Report

- **Branch**: `feature/document-rag`
- **Test Environment**: Windows, Python `3.13.3` (`backend/.venv`), `pytest==9.2.0`
- **Official CI/Docker Target**: Python `3.12` (note: local machine has Python `3.13.3`, not `3.12`)

---

## 1. Automated Test Results (Executed)

| Test Suite | Passed | Failed | Skipped | Notes |
|---|---:|---:|---:|---|
| Existing Backend + Module 4 + Module 5 Baseline | 182 | 0 | 1 | `tests\test_backend.py:115` skipped (requires `TEST_POSTGRES_URL`) |
| `test_rag_document_ids.py` (Phase 2) | 27 | 0 | 0 | Canonical ID normalization & Module 4 `evaluate_rule` |
| `test_rag_ingestion.py` (Phase 3) | 6 | 0 | 0 | Manifest, SHA-256, versioning, timeouts, DB sync |
| `test_rag_pdf_parser.py` (Phase 4 + HTML/OCR hardening) | 7 | 0 | 0 | PDF pages, blank/divider vs scanned detection, corrupted PDF, HTML noise/carousel exclusion |
| `test_rag_chunking.py` (Phase 4) | 3 | 0 | 0 | Deterministic IDs, overlap, DB `chunks` table |
| `test_rag_embeddings.py` (Phase 5, mocked) | 5 | 0 | 0 | Gemini REST payload, normalization, 429/timeout, reuse |
| `test_rag_fusion.py` (Phase 6) | 3 | 0 | 0 | RRF `k=60` math, deduplication, tie-breaking |
| `test_rag_retrieval.py` (Phase 6, SQLite fallback) | 3 | 0 | 0 | Verified/type filtering, plan separation, DB errors |
| `test_rag_extraction.py` (Phase 7, mocked) | 3 | 0 | 0 | JSON Schema extraction, prompt injection, bad JSON/503 |
| `test_rag_citations.py` (Phase 7) | 6 | 0 | 0 | Quote/URL/page/contamination checks, conditional downgrade |
| `test_rag_service.py` (Phase 8 + Module 4 compat) | 5 | 0 | 0 | E2E `discover`, cache revalidation & parser/digest invalidation, Module 4 `evaluate`, `LiveServices` |
| **Total Combined Backend Suite** | **250** | **0** | **1** | **All Module 3 tests use mocks/SQLite; see Section 2** |

---

## 2. Live Integration Tests (Not Yet Executed)
- **PostgreSQL + `pgvector` Migration & Retrieval**: **Not executed** (awaiting Member 1 approval of `0003_rag_chunk_embeddings` and local Docker PostgreSQL startup).
- **Live Gemini Embedding & Extraction Calls**: **Not executed** (no live API credentials run in automated tests).
- **Live End-to-End `discover()` Against Verified Corpus**: **Pending** manual sign-off of `data/manifests/source_verification_worksheet.csv`.

---

## 3. Evaluation Harness Results (`evaluation/module3_eval_harness.py`)
- **Retrieval Benchmark (`30` queries, `28` with gold source IDs, `2` negative no-match queries)** using deterministic TF-IDF offline proxy:
  - **Keyword-only**: `Recall@1 = 1.0`, `Recall@10 = 1.0`, `Precision@1 = 1.0`, `MRR = 1.0`
  - **Semantic-only (offline proxy)**: `Recall@1 = 0.9643`, `Recall@10 = 1.0`, `Precision@1 = 0.9643`, `MRR = 0.9821`
  - **Hybrid RRF (`k=60`)**: `Recall@1 = 1.0`, `Recall@10 = 1.0`, `Precision@1 = 1.0`, `MRR = 1.0`
  *(Note: Offline proxy scores on short corpus descriptors are for harness verification only; live `gemini-embedding-001` + `pgvector` vs PostgreSQL FTS evaluation on full chunks is pending live DB/API approval.)*
- **Requirement Extraction Gold (`10` documents)**: **Pending** live Gemini extraction and Member 5 independent review (`module3_extraction_gold.json`).
- **Citation Audit (`5` initial claim templates)**: **Pending** Member 5 independent audit (`module3_citation_audit.csv`).
