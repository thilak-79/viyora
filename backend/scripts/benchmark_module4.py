
"""Offline performance benchmark for Viyora Module 4."""

import platform
from datetime import datetime, timezone
from statistics import median, quantiles
from time import perf_counter
from uuid import UUID

from app.schemas.models import (
    BusinessProfile,
    Evidence,
    Opportunity,
    Rule,
)

from app.eligibility.service import evaluate
from app.eligibility.ranking import rank


def main():

    profile = BusinessProfile(
        profile_id=UUID(int=1),
        sector="bakery",
        idea="Synthetic benchmark business",
        business_stage="operating",
        registered=True,
        capital_lkr=500000,
        years_operating=3,
        documents=["business_plan"],
    )

    evidence = Evidence(
        evidence_id="ev1",
        source_id="benchmark_source",
        source_url="https://example.invalid/benchmark",
        quote="Synthetic benchmark requirements.",
        retrieved_at=datetime(
            2026, 12, 21, tzinfo=timezone.utc
        ),
    )

    rule_templates = [
        ("registered", "eq", True),
        ("capital_lkr", "gte", 100000),
        ("years_operating", "gte", 2),
        ("sector", "in", ["bakery", "grocery"]),
        ("documents", "document_present", "business_plan"),
    ]

    rules = []

    for i in range(100):

        field, operator, expected = rule_templates[
            i % len(rule_templates)
        ]

        rules.append(
            Rule(
                rule_id=f"r{i}",
                field=field,
                operator=operator,
                expected=expected,
                evidence_ids=["ev1"],
            )
        )

    opportunities = [
        Opportunity(
            opportunity_id=f"opp_{i}",
            title=f"Synthetic Opportunity {i}",
            provider="Benchmark Provider",
            type="loan" if i % 2 == 0 else "tender",
            state="active",
            rules=rules,
            evidence=[evidence],
            is_demo=True,
        )
        for i in range(50)
    ]

    def workload():

        results = [
            evaluate(profile, opportunity)
            for opportunity in opportunities
        ]

        ranked = rank(results, opportunities)

        assert len(ranked) == 50

        assert all(
            item.status == "potentially_eligible"
            for item in results
        )

    # Warm-up
    for _ in range(3):
        workload()

    measurements = []

    # Measured executions
    for _ in range(30):

        start = perf_counter()

        workload()

        elapsed = perf_counter() - start

        measurements.append(elapsed * 1000)

    median_ms = median(measurements)

    p95_ms = quantiles(
        measurements,
        n=20,
        method="inclusive",
    )[18]

    throughput = 5000 / (median_ms / 1000)

    print("\nMODULE 4 PERFORMANCE BENCHMARK")
    print("-" * 45)
    print(f"Python: {platform.python_version()}")
    print(f"Platform: {platform.system()}")
    print("Opportunities: 50")
    print("Rules per opportunity: 100")
    print("Rules per run: 5000")
    print("Warm-up runs: 3")
    print("Measured runs: 30")
    print("-" * 45)

    print(f"Minimum latency: {min(measurements):.2f} ms")
    print(f"Median latency:  {median_ms:.2f} ms")
    print(f"P95 latency:     {p95_ms:.2f} ms")
    print(f"Maximum latency: {max(measurements):.2f} ms")

    print(
        f"Effective throughput: "
        f"{throughput:,.0f} rules/sec"
    )


if __name__ == "__main__":
    main()
