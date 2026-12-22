# Module 5 data plan (targets from the team handbook; adjust with the captain)

| # | Dataset | Owner | Target | Source | Tool |
|---|---|---|---|---|---|
| 1 | Loan + tender source documents | Module 3 owner | 10 verified (30+ later) | bank product pages, procurement notices | module 3 pipeline (you may reuse tools/fetch_source.py) |
| 2 | Registration / readiness sources | YOU | 5-8 official pages | Registrar of Companies, Divisional Secretariat, local authority, tax/EPF/ETF agencies | tools/fetch_source.py |
| 3 | Gold eligibility cases | YOU (+ reviewer) | 50+, all classes | read the clause in #1, label by hand | tools/make_case_matrix.py |
| 4 | Gold extraction rules | Module 3 owner labels, YOU review | 10 docs | #1 documents | evaluation/data/extraction_gold.json |
| 5 | Retrieval queries + gold chunks | YOU + module 3 | 30+ queries | written from real user questions | retrieval_queries.json |
| 6 | Competitor snapshot | YOU | Kandy x 3 categories | OpenStreetMap | tools/osm_snapshot.py |
| 7 | Time study | YOU | 5-10 testers, matched tasks | volunteers, consent first | time_study.csv |
| 8 | Citation audit | YOU + 2nd auditor | 30+ claims | system output vs cited source | citation_audit.csv |
| 9 | Stress cases (incomplete, conflicting, expired) | YOU | 10+ | handbook T01-T09 + yours | gold_cases.csv notes |

Rules: public documents and synthetic profiles only. No real personal data in GitHub.
Holdout split is fixed by case_id hash. Do not tune on it. Labels need a second reviewer.
