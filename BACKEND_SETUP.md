# Viyora backend starter — Option 1

Team Zyntrix | AIconomy International AI Challenge 2026/27

This is the integration spine, not a finished competition submission. It uses the
handbook's profile, rules, evidence and assessment contract. Real financing and
tender retrieval, definitive rule implementation and actual business context
belong to Options 3, 4 and 5. The UI belongs to Option 2.
In DATA_MODE=demo, all opportunity data is explicitly synthetic.
No API key or Docker is necessary for the first smoke test.

## 0. Put the files in the team's repository (Windows + WSL Ubuntu)

Open GitHub, create an empty repository with an initial README if necessary, add
collaborators, and open WSL.

```bash
mkdir -p ~/projects
cd ~/projects
git clone <YOUR_GITHUB_REPO_URL> viyora
cd viyora
git fetch origin
git switch develop
```

If develop does not yet exist:

```bash
git switch main
git pull --ff-only origin main
git switch -c develop
git push -u origin develop
```

Then create your branch. If it already exists remotely, use
`git switch feature/agentic-ai` after fetching instead.

```bash
git switch -c feature/agentic-ai
```

Download the ZIP. Use your real Windows username and download location.
Extract without overwriting any existing repository files; review any conflicts
manually rather than silently replacing another teammate's work.

```bash
unzip -n "/mnt/c/Users/<YOUR_WINDOWS_USERNAME>/Downloads/Viyora_Agentic_Backend_Starter.zip" -d .
cp -n .env.example .env
git check-ignore .env
```

If the last command prints nothing, add .env to your existing .gitignore
before staging anything. Never commit API keys or database files.

## 1. Install the dependency environment (Python 3.12 recommended)

```bash
cd backend
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

If venv is missing on Ubuntu, install the distribution's python3-venv package:
`sudo apt update && sudo apt install python3-venv`.

## 2. Run the database migration and start the server

From backend/ with your virtual environment enabled:
```bash
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Visit http://127.0.0.1:8000/docs and http://127.0.0.1:8000/api/v1/health.
Default SQLite database is backend/viyora.db. Keep server running.

In a second WSL terminal:
```bash
cd ~/projects/viyora/backend
source .venv/bin/activate
python scripts/smoke_test.py
pytest -q
```
Smoke test creates a synthetic profile, queues a run, polls status, checks two
fictional opportunities, verifies a simple illustrative finance calculation,
and writes assessment_demo.html. Open that file locally.
All demo links using example.invalid are deliberately non-real.

## 3. Switch to PostgreSQL + pgvector when ready

Install Docker Engine/Compose or Docker Desktop with WSL integration if needed.
Do not delete existing data volumes. From repo root:
```bash
docker compose up -d db
docker compose ps
```
Edit the root .env:
```dotenv
DATABASE_URL=postgresql+psycopg://viyora:local_dev_only@127.0.0.1:5432/viyora
```
The password is for local testing only; choose stronger values for deployment
and match the user's actual initialized PostgreSQL credentials. Restart backend:
```bash
cd backend
source .venv/bin/activate
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Re-run the smoke test. New PostgreSQL data is separate from SQLite; no automatic
data transfer. With the database already migrated:
```bash
TEST_POSTGRES_URL="postgresql+psycopg://viyora:local_dev_only@127.0.0.1:5432/viyora" pytest -q
```
Migration 0001 creates core tables and enables vector on PostgreSQL.
0002 establishes shared metadata tables. Option 3 must add an embedding column
and vector index matching its verified embedding model/dimension; it is
intentionally not guessed here. Existing deployment database may require the
administrator to enable vector. Review migration names with teammates.

## 4. Understand your actual workflow

LangGraph compiles 7 nodes:
1. Plan discovery (deterministic fallback, optional LLM-generated search queries).
2. Discover opportunities via the RAG service.
3. Validate evidence references, reject demo records in live mode, flag expiration.
4. Verify eligibility via the rule engine; deterministic aggregate independently
   checks all mandatory statuses and never treats unknown as pass.
5. Calculate a financial scenario only when the user supplies assumptions.
6. Enrich with business-readiness and competitor context.
7. Compose result and persist immutable assessment snapshot.

202 Accepted means queued, not completed; frontend polls GET assessment.
Branch logic handles missing data or service failures without inventing results.
Status "completed" only means workflow execution completed; not a bank or tender decision.

## 5. Set optional LLM planning (not necessary to run)

The default uses deterministic query strings so development has no API cost.
If you have a provider offering an OpenAI-compatible chat-completions endpoint,
edit the root .env and restart the backend. Do not send secrets to GitHub.

```dotenv
LLM_BASE_URL=https://YOUR_PROVIDER_ENDPOINT/v1
LLM_API_KEY=YOUR_PRIVATE_API_KEY
LLM_MODEL=YOUR_PROVIDER_MODEL
```

Use the provider's actual documented base URL and model. The adapter sends only
the coarse sector/stage as input for short loan/tender search queries; no
business name, monetary amounts or documents. Invalid responses or unavailable
provider fall back to deterministic planning. The LLM cannot write eligibility
statuses, evidence or financial values. Provider connection is not tested here.
Tell users about any external AI processing before real data is processed.

## 6. Integration with teammates

Read docs/INTEGRATION.md before changing contracts. Start with demo mode. Once
Options 3, 4 and 5 have delivered the real service functions in the agreed
paths, set DATA_MODE=live. Unimplemented modules cause failure/partial states,
not demo fallback. The other owners must test their own outputs and source
validity. Ask frontend owner to import docs/openapi.json and use fixtures.

Generate updated OpenAPI:
```bash
cd backend
source .venv/bin/activate
PYTHONPATH=. python scripts/export_openapi.py
```

## 7. Git and CI

From repository root:
```bash
git status
git diff --check
git check-ignore .env
git add .gitignore .env.example compose.yaml BACKEND_SETUP.md backend data/fixtures docs .github/workflows/backend-ci.yml
git status --short
git commit -m "feat(backend): add typed API and LangGraph integration spine"
git push -u origin feature/agentic-ai
```

Ensure no .env, .venv, .db, credentials, personal files or another person's
unrelated changes appear in the staging area. Review the PR and target develop,
not main. The included Actions workflow starts a pgvector/Postgres database,
migrates schema and runs tests.

## 8. Release boundaries

This is a LOCAL, single-worker hackathon starter with a random session token,
not production authentication. X-Viyora-Session is a bearer capability;
use private high-entropy UUIDv4 values. Before public deployment, implement real
authentication, access control, rate limits, retention, HTTPS and secret
management. In-memory FastAPI background tasks are not a durable job queue:
a restart marks unfinished runs failed. Use a durable worker/queue before scaling
or running multiple API processes. No real provider calls or PostgreSQL server
were used in local unit tests unless indicated in the test report.

Official technical references:
- LangGraph: https://docs.langchain.com/oss/python/langgraph/overview
- FastAPI background tasks: https://fastapi.tiangolo.com/tutorial/background-tasks/
- Alembic: https://alembic.sqlalchemy.org/
- SQLAlchemy psycopg: https://docs.sqlalchemy.org/en/20/dialects/postgresql.html
