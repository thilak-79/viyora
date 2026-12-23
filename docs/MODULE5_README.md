# Viyora Module 5 bundle (business intelligence + evaluation)

## Contents
- backend/app/business_intel/  enrich(profile): readiness steps + OSM competitor lookup
- backend/tests/               enrich tests
- evaluation/                  metrics, charts, runner, tests, synthetic fixtures

## Setup and check (about 2 minutes)
1. python -m venv .venv && source .venv/bin/activate   (Windows: .venv\Scripts\activate)
2. pip install -r requirements.txt
3. Windows: run_checks.bat   |   Linux/macOS/WSL: bash run_checks.sh   (expect 5 + 14 + 4 tests passed, plus a sample run)

## Things to verify by hand
- Live Overpass call: python -c "from app.business_intel.enrich import enrich; print(enrich({'sector':'bakery','district':'Kandy'}).competitor_summary)"  (run inside backend/)
- Replace TODO_VERIFY steps in backend/app/business_intel/data/readiness_steps.json with verified official sources.
- evaluation/data/*.csv|json are SYNTHETIC fixtures; replace with real reviewed cases.
- Align schemas with module 1's shared Pydantic types.

## Bundle 2 additions (evaluation/)
- run_all.py: one command for all metrics -> results/metrics_all.csv + charts
- extraction_eval.py, retrieval_eval.py, study_eval.py: extraction F1, Recall@k/MRR (keyword vs hybrid), time study, citation audit
- robustness.py: null-coercion, dangling-citation, expired-as-active, unflagged-conflict checks
- export_predictions.py: runs gold cases through module 1's live API (needs a running backend)
- data/README.md: file formats for real data; data/sample/ is synthetic

## Bundle 3 additions (data kit)
- tools/fetch_source.py: download an official page/PDF, SHA-256 it, add a manifest row (unverified until you check it)
- tools/make_case_matrix.py: draft gold cases covering every null/true/false combination, stable holdout split, labels left blank
- tools/osm_snapshot.py: save a reproducible OpenStreetMap snapshot; enrich.snapshot_fetch() serves it offline
- docs/DATA_PLAN.md: every dataset, owner, target, tool
