
# Viyora — Module 4

## Financial Intelligence and Eligibility Verification

- Team: Zyntrix
- Owner: Vikashan
- Version: 1.0.0
- Development branch: feature/financial-eligibility

## Overview

Module 4 provides deterministic financial analysis,
loan and tender eligibility verification,
missing-document identification and transparent
opportunity ranking.

The module separates mathematical calculations
and rule evaluation from LLM-generated reasoning.

## Features

### Financial engine

- Fixed-rate amortizing loan calculations
- Monthly installment estimation
- Total interest calculation
- Monthly cash flow after repayment
- Break-even analysis
- Simplified debt-service coverage indicator
- Business capital requirement estimation
- Multi-month cash-flow projection

### Eligibility engine

- Loan and tender eligibility evaluation
- Type-safe deterministic rule operators
- Mandatory and optional requirement handling
- Missing-document identification
- Evidence reference preservation
- Closed and expired opportunity detection
- Explainable preliminary classifications

### Ranking engine

Opportunities are ranked using:

1. Eligibility classification
2. Opportunity availability
3. User preference
4. Mandatory requirement completion
5. Stable opportunity identifier

Closed and expired opportunities are excluded.

Ranking is not an approval probability.

## Integration interfaces

Financial service:

    app.financial_engine.service.calculate(
        scenario: FinanceInput
    ) -> FinanceResult

Eligibility service:

    app.eligibility.service.evaluate(
        profile: BusinessProfile,
        opportunity: Opportunity
    ) -> EligibilityResult

Additional financial functions:

    app.financial_engine.analysis.break_even_units
    app.financial_engine.analysis.affordability
    app.financial_engine.analysis.capital_requirement
    app.financial_engine.analysis.project_cash_flow

Opportunity ranking:

    app.eligibility.ranking.rank(
        results,
        opportunities,
        preferred_type=None,
        as_of=None
    ) -> list[RankedOpportunity]

## Supported rule operators

- eq
- gte
- lte
- in
- contains
- document_present
- review_required

## Eligibility classifications

- potentially_eligible
- potentially_ineligible
- insufficient_information
- closed

A failed mandatory rule takes precedence over
unknown or unverified mandatory requirements.

If there are no mandatory requirements,
the result is insufficient_information.

## Installation

Python 3.12 is recommended.

From the backend directory:

    python -m pip install -r requirements-dev.txt

The core Module 4 implementation requires no
additional third-party dependencies beyond
the existing backend requirements.

## Testing

From the backend directory:

    python -m pytest tests/test_financial_engine.py tests/test_financial_analysis.py tests/test_eligibility.py tests/test_opportunity_ranking.py tests/test_module4_integration.py tests/test_module4_fixtures.py -q

Run the full backend suite:

    python -m pytest -q

## Test fixtures

Versioned synthetic regression fixtures:

    backend/tests/fixtures/module4_v1.json

These fixtures are not independent gold
eligibility evaluation cases.

## Integration status

The existing LiveServices adapter supports
the calculate() and evaluate() interfaces.

API integration tests use real Module 4 services
with synthetic discovery and temporary SQLite.

Advanced financial analysis and opportunity
ranking are available as internal functions.

Exposing these additional features through
the assessment API requires coordination
with the backend owner.

## Limitations

- Loan calculations assume fixed nominal rates,
  regular monthly payments and no additional fees.
- Financial projections assume explicitly supplied
  constant revenue, expenses and debt payments.
- Document checks use exact document identifiers.
- Document presence is based on supplied information
  and does not authenticate the document.
- Unsupported or ambiguous requirements require
  manual review.
- Compound requirements need agreed schema support.
- PostgreSQL integration remains unverified locally.
- Independent eligibility classification accuracy
  has not yet been measured.

## Disclaimer

All financial estimates and eligibility results
are preliminary decision-support information.

They do not constitute bank approval, loan offers,
tender acceptance or guaranteed business outcomes.



## Hardening and Boundary Validation

Additional robustness improvements:

- Negative-zero monetary formatting normalization.
- Loan-maturity-aware cash-flow projections.
- Validation of malformed document identifiers.
- Manual review classification for invalid requirements.
- Financial boundary testing across supported input ranges.
- Rejection of NaN, infinity and invalid repayment periods.

The project_cash_flow() function supports an optional
loan_months parameter representing the remaining
number of loan repayments.

Existing service interfaces remain unchanged.

## Performance Benchmark

Benchmark date: 23 December 2026

### Environment

- CPU: Intel Core i5-1335U (13th Gen)
- Physical cores: 10
- Logical processors: 12
- Reported physical memory: 7.72 GB
- OS: Windows
- Python: 3.12.2

### Workload

- Opportunities: 50
- Rules per opportunity: 100
- Rules per execution: 5,000
- Warm-up executions: 3
- Measured executions: 30
- Total measured rule evaluations: 150,000

### Measured Results

| Metric | Result |
|---|---:|
| Minimum latency | 23.13 ms |
| Median latency | 27.17 ms |
| P95 latency | 52.38 ms |
| Maximum latency | 74.05 ms |
| Effective throughput | 184,035 rules/sec |

The benchmark measures local eligibility evaluation
and opportunity ranking using synthetic opportunities
and preconstructed input models.

It excludes network latency, database operations,
document retrieval and LLM inference.

These results are hardware-specific and do not
represent full application response times.

### Reproduce Benchmark

From the backend directory:

    python -m scripts.benchmark_module4

## Latest Test Results

| Test category | Passed |
|---|---:|
| Existing backend | 49 |
| Financial calculation engine | 7 |
| Advanced financial analysis | 11 |
| Eligibility verification | 28 |
| Opportunity ranking | 12 |
| API integration | 5 |
| Versioned fixtures | 5 |
| Hardening tests | 28 |
| Total | 145 |

Module 4 contributes 96 passing tests.

Full backend suite: 145 passed, 1 skipped.

The skipped test requires PostgreSQL integration.

Independent eligibility classification accuracy
remains pending reviewed gold-case evaluation.
