# Module 5: Business Intelligence, Geospatial Analysis and AI Validation

Status on 28 December 2026. Pilot: Kandy. Preliminary guidance, not lender approval.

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
8 steps with source links. 1 verified by the module owner (tax registration); 7 still need review.

## Validation
| Measure | Proposal target | Result |
|---|---|---|
| Extraction F1 | 85% | Not measured |
| Eligibility accuracy | 90% | Not measured |
| Citation validity | none set here | Not measured (0 of 8 readiness claims audited) |
| Time saved | none set here | Not measured |

- 96 draft cases (64 development, 32 holdout) for two People's Bank schemes. None has been independently reviewed, so none is scored.
- Targets are proposal targets, not results.

## Limitations and next steps
- Get an independent reviewer for the cases, load the two schemes, then run the holdout once.
- Treating the People's Power amount of Rs. 5.0 Mn as a maximum is an assumption.
- One district and three sectors only.
