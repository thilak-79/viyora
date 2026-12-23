# Viyora Frontend

React + TypeScript + Vite + Tailwind CSS v4 + shadcn/ui frontend for Viyora.

## Setup Instructions

```bash
cd frontend
npm install
```

Create `frontend/.env` (optional; defaults to `http://localhost:8000`):

```env
VITE_API_BASE_URL=http://localhost:8000
```

Run the development server:

```bash
npm run dev
```

## Architecture & Authentication

- **API Client (`src/lib/api.ts`)**: Typed `fetch` wrapper using `VITE_API_BASE_URL` with `ApiError` handling.
- **Session Authentication (`getOrCreateSessionId`)**: Automatically generates and persists a UUIDv4 token in `localStorage` (`viyora_session_id`) via `crypto.randomUUID()` and attaches it as `X-Viyora-Session` to all protected `/api/v1/*` requests (omitted on `/api/v1/health`).
- **TanStack Query (`src/hooks/useAssessment.ts`)**:
  - `useHealthQuery`, `useCreateProfileMutation`, `usePatchProfileMutation`, `useCreateAssessmentMutation`
  - `useAssessmentQuery(runId)`: Polls `GET /api/v1/assessments/{run_id}` every `2s` while `state` is `queued` or `running`.
  - `useOpportunityDetailQuery(opportunityId, runId)` & `useAssessmentReportQuery(runId)`
- **Shared State (`src/context/ProfileContext.tsx`)**: Persists `viyora_profile_id` and `viyora_run_id` in `localStorage` and keeps `dataSourceMode` (`'api' | 'mock'`) explicitly separate—API mode never falls back to mock data.
- **Code Splitting (`src/App.tsx`)**: Route-based `React.lazy` + `Suspense` across all 10 pages.

## Implemented Pages & Integrations

- **Dashboard (`/`)**: Personalized business overview, profile completion, `Awaiting assessment` / `Demo Data` / `Live Data` / `Mock Data` badges, `—` placeholders before completion, and `AssessmentStateNotice` for polling/partial/error states.
- **Business Profile (`/business-profile`)**: 4-step form matching `ProfileInput` with per-step validation, `null` preservation for unknown fields, and `POST/PATCH /api/v1/profiles` + `POST /api/v1/assessments`.
- **Financing Discovery (`/financing-discovery`) & Tender Discovery (`/tender-discovery`)**: Mapped to `assessment.data.opportunities` and `assessment.data.results`, prioritizing `active` over `unknown` and `closed` opportunities, with search, filtering, sorting, and detail dialogs.
- **Eligibility Assessment (`/eligibility-assessment`)**: Maps `results`, `opportunities`, and `evidence` into requirement checks, missing documents, next actions, and source citations with preliminary disclaimers.
- **Financial Analysis (`/financial-analysis`)**: Interactive LKR loan amortization & monthly cash-flow modeling with Recharts (`PieChart`, `BarChart`) and `Run Backend Scenario` submission.
- **Competitor Analysis (`/competitor-analysis`)**: Interactive OpenStreetMap (`react-leaflet`) with `CircleMarker` popups mapped from `assessment.data.competitors`.
- **Business Readiness (`/business-readiness`)**: Maps `assessment.data.readiness` (`completed`, `missing`, `needs_review`) with progress tracking and source links.
- **Roadmap (`/roadmap`)**: Prioritized action plan generated from `readiness` steps and `missing_documents`.
- **Reports (`/reports`)**: Print-ready assessment report with `Print / Export PDF` (`window.print()`) and `Export HTML` from `GET /api/v1/assessments/{run_id}/report`.

## Build, Lint & Test Results

- `npm run build` (`tsc -b && vite build`): **Passed** (`0` errors; initial JS bundle `343.56 kB`, gzip `111.69 kB`).
- `npm run lint` (`eslint .`): **Passed** (`0` errors; `2` unused-directive warnings in `src/components/ui/badge.tsx` and `src/components/ui/button.tsx`).
- `npm test` (`vitest run`): **Passed** (`1` test file, `6/6` tests passed in `src/__tests__/viyora.test.tsx`).

## Known Limitations & Pending Work

- **Supabase Bearer Authentication**: Pending; the frontend currently uses the prototype `X-Viyora-Session` UUIDv4 header required by `backend/app/api/deps.py`.
- **E2E Browser Tests**: Playwright is not yet configured, and live end-to-end verification against a running FastAPI server on port `8000` is pending backend dependencies (`fastapi`) in the local Python environment.
