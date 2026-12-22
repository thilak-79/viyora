# Local verification (22 December 2026)

Environment: Python 3.12; dependencies pinned in requirements files.
- LangGraph graph compiled and invoked successfully.
- pytest: 10 passed, 1 skipped. The skipped test requires a migrated PostgreSQL server.
- SQLite: Alembic upgrade to 0002_shared_sources successful; alembic check:
  "No new upgrade operations detected."
- Real local HTTP smoke: Uvicorn server, /health, profile POST,
  assessment POST (202), polling, synthetic loan/tender result,
  LKR 10,000.00 monthly zero-interest illustration, HTML report.
- Actual synthetic assessment result exported at data/fixtures/assessment_demo.json.
- No live LLM provider or actual bank/tender/competitor service tested.
- No local PostgreSQL service available; configured PostgreSQL integration tests
  in CI must be executed by the team when merged.
- FastAPI BackgroundTasks are local/single-worker and not durable across restart.
- This is a starter backend, not a complete product or measured AI accuracy result.
