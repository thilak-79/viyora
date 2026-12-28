# Holdout run (once only)

Before: the holdout cases are reviewed, and opp_ln_peoples_smed and opp_ln_peoples_power are loaded.
On 28 December a fresh local database returned no result for either scheme.

1. `python tools\apply_review.py "Reviewer Name" docs\REVIEWER_VIEW_HOLDOUT.csv`
2. Window A: `cd backend`, `set ASSESSMENT_RATE_PER_MINUTE=100`, `python -m alembic upgrade head`,
   `python -m uvicorn app.main:app --port 8000`
3. Window B: `cd evaluation`, `python export_predictions.py --gold data\gold_cases.csv --split holdout`,
   then `python run_all.py --data data --out results --split holdout`

The default limit of 10 assessments per minute makes some cases fail, so step 2 raises it.
