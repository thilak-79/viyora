# Viyora — Module 3: Document Intelligence & Hybrid RAG

- **Owner**: Member 3 (Document Intelligence & RAG)
- **Branch**: `feature/document-rag`
- **Service Entrypoint**: `backend/app/rag/service.py` → `discover(profile: BusinessProfile, plan: DiscoveryPlan) -> list[Opportunity]`

---

## 1. Overview & Problem Statement
Sri Lankan SMEs struggle to discover genuine bank financing schemes and government procurement tenders because eligibility criteria, required documents, and deadlines are scattered across PDF brochures, key fact documents (KFDs), and HTML portals.

Module 3 builds an **evidence-backed Document Intelligence & Hybrid RAG** pipeline that:
1. Collects, hashes (SHA-256), and versions official public loan and tender documents.
2. Extracts page-aware PDF and HTML text while detecting scanned/OCR-required pages.
3. Chunks text without crossing page boundaries so every quote remains traceable.
4. Embeds chunks with Google Gemini (`gemini-embedding-001`, 768-D) for `pgvector` semantic search.
5. Combines PostgreSQL full-text search and `pgvector` cosine similarity via **Reciprocal Rank Fusion (RRF)**.
6. Extracts structured `Opportunity` rules using Gemini JSON Schema while isolating untrusted document text from prompt injection.
7. Validates every citation, URL, page number, and rule type before returning `Opportunity` objects to Member 4's eligibility engine.

---

## 2. Architecture

```mermaid
flowchart TD
    A["Official Bank PDFs & Gov Tender Portals"] --> B["ingestion.py<br/>Fetch, SHA-256, Manifest CSV"]
    B --> C["pdf_parser.py<br/>Page-aware PDF / HTML + OCR Flags"]
    C --> D["chunking.py<br/>Page & Section Chunks (1000 / 150)"]
    D --> E["embeddings.py<br/>Gemini gemini-embedding-001 (768-D)"]
    E --> F["PostgreSQL + pgvector<br/>chunks (HNSW + GIN) & sources"]
    G["DiscoveryPlan<br/>loan_query + tender_query"] --> H["retrieval.py<br/>Keyword FTS (Top-20) + Semantic (Top-20)"]
    F --> H
    H --> I["fusion.py<br/>Reciprocal Rank Fusion (k=60 -> Top-10)"]
    I --> J["extractor.py<br/>Gemini JSON Schema + Untrusted Delimiters"]
    J --> K["validators.py<br/>Quote, URL, Page, Operator & Conditional Checks"]
    K --> L["service.py: discover(profile, plan)<br/>Deduplicated <= 50 Opportunities"]
    L --> M["Module 4: evaluate(profile, opportunity)"]
```

---

## 3. Directory Structure

```text
backend/app/rag/
  __init__.py
  document_ids.py   # Confirmed & proposed canonical snake_case document IDs
  ingestion.py      # Official source fetching, SHA-256, versioning, manifest & DB sync
  pdf_parser.py     # Page-aware PDF (PyMuPDF/pypdf) & HTML (BeautifulSoup) extraction
  chunking.py       # Deterministic page-aware chunking (size=1000, overlap=150)
  embeddings.py     # Gemini embedContent / batchEmbedContents + incremental re-embedding
  fusion.py         # Reciprocal Rank Fusion (k=60)
  retrieval.py      # PostgreSQL FTS + pgvector cosine search (with SQLite unit-test fallback)
  extractor.py      # Structured Gemini extraction + versioned ExtractionCache
  validators.py     # 14-point evidence, citation, rule & conditional hardening validator
  service.py        # Mandatory discover(profile, plan) entrypoint

backend/tests/
  test_rag_document_ids.py
  test_rag_ingestion.py
  test_rag_pdf_parser.py
  test_rag_chunking.py
  test_rag_embeddings.py
  test_rag_fusion.py
  test_rag_retrieval.py
  test_rag_extraction.py
  test_rag_citations.py
  test_rag_service.py

data/manifests/
  sources_manifest.csv              # Shared manifest (preserves rs_001-rs_008)
  source_opportunity_map.json       # Multi-document grouping (e.g. tn_003 + tn_006)
  source_verification_worksheet.csv # Manual verification sign-off worksheet

data/fixtures/
  rag_sample_opportunities.json     # Synthetic contract-validated sample outputs

evaluation/
  module3_eval_harness.py
  data/module3_extraction_gold.json
  data/module3_retrieval_queries.json
  data/module3_citation_audit.csv
```

---

## 4. Technologies & Dependencies
- **Runtime**: Python 3.12 (CI/Docker) / tested locally on Python 3.13.3, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, `httpx`.
- **Document Processing**: `pypdf==6.21.4` (and optional `pymupdf`), `beautifulsoup4==4.15.0`.
- **Embeddings & LLM**: Google Gemini `gemini-embedding-001` (`768` dimensions, L2-normalized) via REST `embedContent` / `batchEmbedContents`; Gemini chat-completions JSON Schema (`gemini-2.5-flash`).
- **Vector & Lexical Storage**: PostgreSQL 16 + `pgvector` (HNSW `vector_cosine_ops` + GIN `to_tsvector`).
- **Proposed Dependency Additions** (pending Member 1 approval in `backend/requirements.txt`):
  - `pypdf==6.21.4` (move from `requirements-dev.txt` to runtime)
  - `beautifulsoup4==4.15.0`
  - `pgvector>=0.3.6`

---

## 5. Setup, Configuration & Commands

### Environment Variables (`.env`)
```dotenv
DATABASE_URL=postgresql+psycopg://viyora:local_dev_only@127.0.0.1:5432/viyora
DATA_MODE=live
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_API_KEY=<YOUR_GEMINI_API_KEY>
LLM_MODEL=gemini-2.5-flash
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSION=768
```

### Run Tests & Evaluation Harness
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_rag_*.py -v
.\.venv\Scripts\python.exe -m pytest -q -ra
.\.venv\Scripts\python.exe ..\evaluation\module3_eval_harness.py
```

---

## 6. Key Design Decisions
- **Chunking (`chunk_size=1000`, `chunk_overlap=150`)**: Keeps full eligibility clauses intact while preventing boundary splits; chunks **never** cross PDF page boundaries so `page` citations remain exact.
- **Hybrid Retrieval & RRF (`k=60`)**: Combines PostgreSQL `ts_rank_cd` (Top-20) and `pgvector` cosine distance (Top-20) into Top-10 deduplicated chunks per query (`plan.loan_query` and `plan.tender_query` run separately).
- **Trusted Citation Construction**: The LLM returns only `chunk_id` and verbatim `quote`; Python populates `source_id`, `source_url`, `page`, `section`, and `retrieved_at` from trusted DB/ingestion records.
- **Conditional Rule Hardening**: If a `mandatory=True` rule cites conditional/optional text (`"if applicable"`, `"optional"`, `"may submit"`, etc.), `validators.py` downgrades it to `operator="review_required"` so Member 4 never falsely marks an applicant `potentially_ineligible`.

---

## 7. Integration Handoff Summary
- **Member 1**: `app.rag.service.discover(profile, plan)` ready; review [MIGRATION_PROPOSAL_0003.md](file:///d:/RAG/docs/MIGRATION_PROPOSAL_0003.md) and `pgvector`/`beautifulsoup4`/`pypdf` runtime dependencies.
- **Member 2**: See [DOCUMENT_IDENTIFIERS.md](file:///d:/RAG/docs/DOCUMENT_IDENTIFIERS.md) and [rag_sample_opportunities.json](file:///d:/RAG/data/fixtures/rag_sample_opportunities.json) for confirmed/proposed document IDs and `active`/`closed`/`unknown` states.
- **Member 4**: All rules emit only supported operators (`eq`, `gte`, `lte`, `in`, `contains`, `document_present`, `review_required`) and confirmed document IDs (`business_registration`, `business_plan`, `supplier_registration`); unconfirmed document labels degrade to `review_required`.
- **Member 5**: See [SOURCE_VERIFICATION_INVENTORY.md](file:///d:/RAG/docs/SOURCE_VERIFICATION_INVENTORY.md), `data/manifests/source_verification_worksheet.csv`, and `evaluation/data/module3_*` for independent review and audit.

---

## 8. Known Limitations & Pending Approvals
1. **Verified Corpus vs. Live DB Ingestion**: All 15 readable source documents (13 distinct opportunities) are manually `verified` in `sources_manifest.csv` and `source_verification_worksheet.csv` (`tn_001`, `tn_005`, `tn_009` remain `unverified` and excluded), but they have not yet been ingested/embedded into a live PostgreSQL + `pgvector` database.
2. **Database Migration `0003`**: Pending Member 1 approval; live PostgreSQL/`pgvector` and live Gemini end-to-end runs have not been executed yet.
3. **OCR**: Scanned PDFs (`tn_001`, `tn_009`) are detected and flagged `OCR_REQUIRED` and excluded from live discovery.
4. **Partial IFB (`tn_004`)**: Full bidding document requires a LKR 3,500 fee; `ifb_only_paid_bidding_doc` completeness is recorded so additional requirements are not assumed absent.
