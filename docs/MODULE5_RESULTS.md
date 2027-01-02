# Module 5: Business Intelligence, Geospatial Analysis and AI Validation

Status on 2 January 2027. Pilot: Kandy. Preliminary guidance, not lender approval.

## What was built
- `enrich(profile)` returns a readiness checklist, nearby competitors and warnings.
- Competitor lookup from OpenStreetMap, with duplicate handling, a saved fallback and record links.
- Evaluation tools: draft test cases, reviewer import, citation audit sheet and scoring.

## Geospatial results
Within a straight-line distance of an approximate Kandy centre. Map data: 23 December 2026, (c) OpenStreetMap contributors (ODbL).

| Sector | 500 m | 1 km | 2 km |
|---|---|---|---|
| Bakery | 4 | 8 | 13 |
| Grocery | 6 | 11 | 17 |
| Tailoring | 0 | 0 | 0 |

Figure: `docs/figures/competitor_map.png`.

- These are observed records, not a census. Zero tailoring records does not show there are no tailors.
- Three of the 17 grocery records look doubtful and have not been checked.

## Readiness checklist
8 steps with source links. 5 checked against their saved sources: tax registration by the module owner; business name registration and three food steps with AI assistance. 3 still need review: trade licence (sources conflict), company registration (old page) and environmental licence (2026 amendment Act not checked).

## Validation
| Measure | Proposal target | Result |
|---|---|---|
| Extraction F1 | 85% | Not measured |
| Eligibility accuracy | 90% | Not measured |
| Citation validity | none set here | Not measured (0 of 8 readiness claims audited) |
| Time saved | none set here | Not measured |

- 96 draft cases (64 development, 32 holdout) for two People's Bank schemes. None has been independently reviewed, so none is scored.
- Targets are proposal targets, not results.

## Software checks (main, commit c6211d7)
Run on Linux with Python 3.12: backend 284 passed, 11 skipped; tools and evaluation 25 passed. These are software tests, not accuracy results.

## Intended impact
Viyora aims to help a small business owner find relevant loans and tenders, see which conditions they meet and know what to check next, with links to the source. This has not been tested with business owners, and research time saved has not been measured.

## Evaluation method (planned)
- Eligibility: 32 holdout cases, independently reviewed, run once on a frozen commit; report accuracy and a confusion matrix.
- Requirement extraction: precision, recall and F1 against independently reviewed rules.
- Citations: a person checks each claim against its source.

## Limitations
- One pilot district (Kandy) and three sectors for competitor data.
- OpenStreetMap coverage is incomplete.
- Test cases use synthetic business profiles and two People's Bank schemes.
- Treating the People's Power amount of Rs. 5.0 Mn as a maximum is an assumption.
- Output is preliminary guidance, not lender approval.
