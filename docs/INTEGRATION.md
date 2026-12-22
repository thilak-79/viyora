# Integration contract v0.1.0

## Ownership
- Option 1 (Thilakshan): app/config.py, app/main.py, app/api/, app/schemas/,
  app/db/, app/agents/, app/integrations/, alembic, CI.
- Option 2: frontend/ (UI).
- Option 3: backend/app/rag/ (real source discovery and retrieval).
- Option 4: backend/app/eligibility/ and backend/app/financial_engine/.
- Option 5: backend/app/business_intel/ and evaluation/.
Do not change another owner's files without coordination. New migration and
shared schema changes require review from Option 1 and affected consumers.

## All four API consumers
All profile/run routes require a private random UUIDv4 header X-Viyora-Session.
Generate once per browser session (crypto.randomUUID()); send same value
on all calls; do not share or log it. /health and /docs are public local routes.
Later replace capability tokens with real authentication.

- POST /api/v1/profiles: body ProfileInput, 201 BusinessProfile incl profile_id.
- GET /api/v1/profiles/{id}: owned profile.
- PATCH /api/v1/profiles/{id}: changed fields only. Null explicitly means unknown.
- POST /api/v1/assessments: {"profile_id":"<uuid>","scenario":null} or FinanceInput;
  202 {"run_id":"<uuid>","state":"queued"}. Reuse Idempotency-Key for retrying
  the SAME request (not new action); new key for deliberate rerun.
- GET /api/v1/assessments/{run_id}: poll every ~1s until completed/partial/failed.
  Persisted result includes opportunities (full snapshots), results (checks),
  financial_scenarios, readiness, competitors, warnings, trace, planner, mode.
- GET /api/v1/opportunities/{opportunity_id}?run_id=<uuid>: snapshot detail.
- GET /api/v1/assessments/{run_id}/report: HTML; fetch with session header,
  offer print/download. Use a sandboxed preview rather than injecting untrusted HTML.
  409 if still queued/running.
- 422 invalid input; 404 missing or other owner's resource; 409 conflict; 503 DB unready.
Display DEMO mode and is_demo on all fake data. See docs/openapi.json and fixtures.

## Option 3 contract
Place functions in backend/app/rag/service.py:
```python
from app.schemas.models import BusinessProfile, DiscoveryPlan, Opportunity

def discover(profile: BusinessProfile, plan: DiscoveryPlan) -> list[Opportunity]:
    # query real public source corpus using plan.loan_query and plan.tender_query.
    # return validated Opportunity objects. [] is valid for no matches.
    # raise on retrieval failure so the orchestrator reports failure, not no matches.
    ...
```
Preserve pages, URLs and versioned source IDs. All rule evidence references must
exist in the opportunity. Limit 50 opportunities per run and deduplicate IDs.
Set is_demo=False only for verified source material. Use review_required for
ambiguous or unsupported requirements. Source validity and semantics require
human review; reference validation alone is insufficient. Use the shared DB
tables created in migrations. Create a new reviewed migration for embedding
dimension and vector index; do not rewrite applied migrations.

## Option 4 contract
Place functions in backend/app/eligibility/service.py and
backend/app/financial_engine/service.py:
```python
from app.schemas.models import (
    BusinessProfile, Opportunity, EligibilityResult, FinanceInput, FinanceResult
)

def evaluate(profile: BusinessProfile, opportunity: Opportunity) -> EligibilityResult:
    # one check per rule; carry original evidence IDs; no inferred facts.
    # pass/fail/unknown/review_required; preserve actual/expected values.
    ...

def calculate(scenario: FinanceInput) -> FinanceResult:
    # use Decimal, preserve assumptions, return money strings to 2 decimal places.
    ...
```
The orchestrator independently aggregates mandatory statuses and rejects
result candidates with mismatched checks/evidence or altered finance assumptions.
A closed candidate is not evaluated as active. Availability unknown is warned.
The demo evaluator is intentionally minimal and does NOT replace real rule work.

## Option 5 contract
Place function in backend/app/business_intel/service.py:
```python
from app.schemas.models import BusinessProfile, ContextResult

def enrich(profile: BusinessProfile) -> ContextResult:
    # return source-backed readiness and observed competitors, or empty lists
    # with coverage warnings. Raise if service unexpectedly unavailable.
    ...
```
No invented places or guidance. Source-backed context is separate from eligibility.
Independent holdout evaluation belongs to this role. Avoid interpreting map
coverage as market size.

## Test handoff and definition of done
Each module: typed functions above, unit tests, versioned fixture data, README,
prerequisite configuration and a PR into develop. Set DATA_MODE=live only for
end-to-end integration; never use demo fixtures to present as real opportunities.
Add package __init__.py files for the new service packages.
Ensure all external calls have finite timeouts and bounded retries. LangGraph's
starter protects against exceptions but cannot forcibly interrupt arbitrary
blocking Python functions. Do not use real user financial or identity data in the
demo. Keep tests reproducible with mocks or public/synthetic fixtures.
