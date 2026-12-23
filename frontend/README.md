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

## Implemented Features

- **Design System & Layout**: Light-theme fintech design system (`oklch` emerald primary, neutral slate surfaces, `Geist Variable` typography) with collapsible desktop sidebar, mobile navigation drawer, and active route highlighting (`src/layouts/AppLayout.tsx`).
- **All 10 Application Pages**:
  - `Dashboard` (`/`): Business overview, profile completion, assessment status, financing/tender matches, eligibility summary, financial overview, pending tasks, quick actions, loading (`Skeleton`), empty, and error states.
  - `Business Profile` (`/business-profile`): 4-step form matching `ProfileInput` with per-step validation, `null` preservation for unknown fields, and backend `createProfile` / `patchProfile` + `createAssessment` integration.
  - `Financing Discovery` (`/financing-discovery`) & `Tender Discovery` (`/tender-discovery`): Search, state (`active`, `closed`, `unknown`) & eligibility filtering, sorting, opportunity detail dialogs, and source links.
  - `Eligibility Assessment` (`/eligibility-assessment`): Preliminary status, pass/fail/unknown/review-required checks, missing documents, next actions, and source evidence panel.
  - `Financial Analysis` (`/financial-analysis`): Interactive LKR loan amortization & monthly cash-flow modeling with Recharts (`PieChart`, `BarChart`).
  - `Competitor Analysis` (`/competitor-analysis`): Interactive OpenStreetMap (`react-leaflet`) with `CircleMarker` popups, search, and district filtering.
  - `Business Readiness` (`/business-readiness`): Compliance & document checklist synced with `ProfileContext` and official source links.
  - `Roadmap` (`/roadmap`): Phased, prioritized action plan with completion tracking.
  - `Reports` (`/reports`): Print-ready assessment report with `window.print()` PDF export and clear `Verified` / `Mock` / `Null` provenance labels.
- **API Client & TanStack Query**: `src/lib/api.ts` and `src/hooks/useAssessment.ts` with `2s` polling for `queued`/`running` assessments.

## Build & Lint Results

- `npm run build` (`tsc -b && vite build`): **Passed** (`0` TypeScript/Vite errors; `dist/assets/index-Bf3rbVoU.css` 69.08 kB, `dist/assets/index-tj5skCly.js` 1,158.18 kB).
- `npm run lint` (`eslint .`): **0 errors** in all application pages, layouts, context, and API client; **2 pre-existing errors** in generated `shadcn/ui` primitives (`src/components/ui/badge.tsx` and `src/components/ui/button.tsx` for `react-refresh/only-export-components`).

## Known Limitations & Unresolved Integration Items

- No automated unit/E2E test runner (e.g. Vitest/Playwright) is configured in `frontend/package.json`.
- `DashboardPage`, `FinancingDiscoveryPage`, `TenderDiscoveryPage`, `EligibilityAssessmentPage`, `CompetitorAnalysisPage`, `BusinessReadinessPage`, `RoadmapPage`, and `ReportsPage` currently render clearly labelled mock datasets until wired to live `useAssessmentQuery(runId)` responses.
- Bundle size warning from Vite (`index-tj5skCly.js` > 500 kB) due to `recharts` and `leaflet` being bundled in the main chunk; route-level `React.lazy()` code-splitting can be added next.
