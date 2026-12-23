# Module 5 bundle v5 (for a fresh clone of the captain's repo)
Base tested: feature/agentic-ai at a1dc79b (22 Dec 2026).
Contents: business_intel/, evaluation/ (synthetic sample data only), tools/, tests, run_checks.bat.
Changes since v4: service.enrich returns the shared ContextResult; one retry when Overpass is busy;
export_predictions.py sends X-Viyora-Session and the required profile fields.
Not tested: Windows, live Overpass, the running API, PostgreSQL.
Tell the captain: tools/, run_checks.bat and requirements-module5.txt are new top-level files.
