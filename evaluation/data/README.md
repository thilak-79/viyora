# Real data goes here (data/). Sample fixtures in data/sample/ are SYNTHETIC.
Run on real data:  python run_all.py --data data --out results

| File | Format |
|---|---|
| gold_cases.csv | case_id,profile_json,candidate_id,rule_ref,expected_status,labeler,reviewer,split,notes |
| predictions.json | [{"case_id","predicted_status"}] (made by export_predictions.py) |
| run_log.csv | case_id,state,latency_s (made by export_predictions.py) |
| extraction_gold.json / extraction_pred.json | {doc_id: [[field, operator, value], ...]} |
| retrieval_queries.json | [{"query_id","gold_ids":[chunk ids]}] |
| retrieval_runs.json | {"keyword": {query_id: [ranked ids]}, "hybrid": {...}} |
| time_study.csv | participant,task_id,method(manual|viyora),minutes,answer_correct(1/0) |
| citation_audit.csv | claim_id,supported(1/0),auditor |

Rules: statuses are potentially_eligible | potentially_ineligible | insufficient_information | closed.
Only cases with a filled reviewer are scored. Do not tune on the holdout split.
Missing files are skipped and reported, never faked.
