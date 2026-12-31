# Viyora Frontend

React + TypeScript + Vite + Tailwind CSS v4 + shadcn/ui frontend for Viyora.

## Setup Instructions

```bash
cd frontend
npm install
```

Create `frontend/.env.local` (optional; defaults to `http://localhost:8000`):

```env
VITE_API_BASE_URL=http://localhost:8000
```

Run the development server:

```bash
npm run dev
```

## Architecture & Authentication

- **API Client (`src/lib/api.ts`)**: Typed `fetch` wrapper using `VITE_API_BASE_URL` with `ApiError` handling.
- **Authentication**: For local session-header testing set `VITE_AUTH_MODE=session`. For a Supabase backend set `VITE_AUTH_MODE=supabase`, `VITE_SUPABASE_URL`, and `VITE_SUPABASE_PUBLISHABLE_KEY` (or the existing `VITE_SUPABASE_ANON_KEY`). Use only public browser keys. Restart Vite after editing local settings.
- Protected API requests, HTML previews and PDF downloads use the same authentication mode. Health is public.
- **TanStack Query (`src/hooks/useAssessment.ts`)**:
  - `useHealthQuery`, `useCreateProfileMutation`, `usePatchProfileMutation`, `useCreateAssessmentMutation`
  - `useAssessmentQuery(runId)`: Polls `GET /api/v1/assessments/{run_id}` every `2s` while `state` is `queued` or `running`.
  - `useOpportunityDetailQuery(opportunityId, runId)` & `useAssessmentReportQuery(runId)`
- **Shared State (`src/context/ProfileContext.tsx`)**: Persists `viyora_profile_id` and `viyora_run_id` in `localStorage` (scoped by account in Supabase mode) and keeps `dataSourceMode` (`'api' | 'mock'`) explicitly separate—API mode never falls back to mock data.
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
- **Reports (`/reports`)**: Preview the saved assessment and export its HTML or PDF, including saved advanced finance inputs.

## Validation

Run `npm ci`, `npm run lint`, `npm run build` and `npm run test`. In Supabase mode, check sign-in, profile restoration, opportunity ranking, financial scenarios, both report downloads, and sign-out with two separate test accounts.
