# Demo checklist and 10-minute outline

Use synthetic business details only. Say "synthetic demo data" before showing any opportunity.

## Offline demo (fallback, and the version that works today)

No internet, key, Docker or Supabase needed once packages are installed. Run from the repository root.

Window A, backend. If you have a `.env`, leave its `LLM_BASE_URL` blank so that no outside call is made:

```powershell
$env:DATA_MODE='demo'; $env:APP_ENV='local'; $env:AUTH_MODE='session'; $env:DATABASE_URL='sqlite:///./viyora_demo.db'; Set-Location backend
```
```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Window B, frontend (`npm ci` is needed only once):

```powershell
Set-Location frontend; npm ci
```
```powershell
$env:VITE_AUTH_MODE='session'; $env:VITE_API_BASE_URL='http://localhost:8000'; npm run dev
```

Open `http://localhost:5173`. Close both windows afterwards so these settings are gone.
Say aloud: **"This is the offline demo. The opportunities and their rule checks are synthetic. Finance,
ranking and the report use the real backend code."** Competitor and readiness pages are empty in demo mode,
and the map background needs internet.

## Browser acceptance checklist

Record date, tester, commit and pass/fail. Items marked H need the hosted site with two test accounts.

| # | Do this | Expect |
|---|---|---|
| 1 H | Open a page while signed out | Login page |
| 2 H | Sign in as account A | Dashboard; no error |
| 3 | Save a profile, clicking Save **once** | "Profile Saved"; one assessment starts |
| 4 | Reload the page | Same profile returns. It is remembered per browser, not on a second device |
| 5 | Eligibility Assessment | Each rule shows pass, fail or unknown, with quote, page or section, and link |
| 6 | Leave a field unknown and run again | "Needs more info", never a guessed pass |
| 7 | Financing and Tender Discovery | Closed items say "Not ranked: closed"; ranks match the report |
| 8 | Finance: LKR 120,000, 0%, 12 months, Run Backend Scenario | LKR 10,000.00 a month in the page and the report |
| 9 | Business Readiness | Demo: empty with a warning. Live: steps marked "Needs Review" |
| 10 | Competitor Analysis | Demo: empty with a warning (the page badge wrongly says "Live Assessment"). Live: OpenStreetMap credit and coverage warning |
| 11 | Reports: Export HTML and Export PDF | Both open; same ranks, evidence and payment as the pages |
| 12 H | Sign out, sign in as account B | None of A's profile, assessment or report is visible |
| 13 H | As B, open every page | Only B's data or an empty state. Direct API access by another user is covered by automated tests (404) |
| 14 H | Sign back in as A | A's profile and assessment return |
| 15 | Stop the backend, then refresh | A clear error, not old or invented results |

## 10-minute outline

| Time | Show | Say |
|---|---|---|
| 0:00 | Title | The problem: small businesses cannot easily see which loans and tenders fit them |
| 1:00 | Business Profile | Unknown stays unknown; we do not fill gaps |
| 2:30 | Discovery | These are synthetic examples. Ranking is an order, not an approval chance |
| 4:00 | Eligibility Assessment | These checks are synthetic. In live mode fixed rules decide, not the language model, and each rule keeps its evidence |
| 5:30 | Financial Analysis | The same calculation goes into the saved report |
| 6:30 | Export PDF | It is a saved snapshot with sources and warnings |
| 7:30 | One architecture slide | LangGraph steps, evidence checks, and honest failure when a source is unavailable |
| 8:30 | Limits slide | Live document search is built but not yet run on the real documents; accuracy is not yet measured |
| 9:30 | Close | Next: index the 15 reviewed documents and finish the independent review |

Do not say that the system is live, approved by a lender, or meets the 85% or 90% targets.
Those results do not exist yet.
