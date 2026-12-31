
"""Boundary and robustness tests for Viyora Module 4."""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.schemas.models import (
    FinanceInput,
    BusinessProfile,
    Evidence,
    Opportunity,
    Rule,
)

from app.financial_engine.service import (
    calculate,
    format_money,
)

from app.financial_engine.analysis import project_cash_flow
from app.eligibility.service import evaluate


D = Decimal


# Financial boundary tests

@pytest.mark.parametrize(
    "principal,rate,months,payment,interest",
    [
        (1, 0, 600, "0.00", "0.00"),

        (
            10**12, 100, 600,
            "83333333333.33",
            "49000000000000.00",
        ),

        (
            10**12, 12, 1,
            "1010000000000.00",
            "10000000000.00",
        ),

        (
            10**12, 1e-30, 600,
            "1666666666.67",
            "0.00",
        ),

        (
            1000000, 12, 36,
            "33214.31",
            "195715.15",
        ),
    ],
)
def test_financial_boundaries(
    principal,
    rate,
    months,
    payment,
    interest,
):
    scenario = FinanceInput(
        principal_lkr=principal,
        annual_interest_rate_pct=rate,
        months=months,
    )

    result = calculate(scenario)

    assert result.monthly_payment_lkr == payment
    assert result.total_interest_lkr == interest


@pytest.mark.parametrize(
    "rate",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        -1,
        101,
    ],
)
def test_invalid_interest_rates(rate):

    with pytest.raises(ValidationError):

        FinanceInput(
            principal_lkr=100000,
            annual_interest_rate_pct=rate,
            months=12,
        )


def test_negative_zero_normalization():

    assert format_money(D("-0.001")) == "0.00"
    assert format_money(D("-0.005")) == "-0.01"
    assert format_money(D("0.005")) == "0.01"


# Cash-flow maturity tests

@pytest.mark.parametrize(
    "loan_months,expected_balance",
    [
        (None, "700000.00"),
        (0, "1060000.00"),
        (6, "880000.00"),
        (12, "700000.00"),
    ],
)
def test_cash_flow_loan_maturity(
    loan_months,
    expected_balance,
):

    result = project_cash_flow(
        opening_cash=D("100000"),
        monthly_revenue=D("250000"),
        monthly_cost=D("170000"),
        monthly_payment=D("30000"),
        months=12,
        loan_months=loan_months,
    )

    assert len(result) == 12
    assert result[-1] == D(expected_balance)


@pytest.mark.parametrize(
    "loan_months",
    [-1, 601, True],
)
def test_invalid_remaining_loan_duration(loan_months):

    with pytest.raises(ValueError):

        project_cash_flow(
            opening_cash=D("100000"),
            monthly_revenue=D("250000"),
            monthly_cost=D("170000"),
            monthly_payment=D("30000"),
            months=12,
            loan_months=loan_months,
        )


# Eligibility robustness tests

def make_document_case(label, documents):

    profile = BusinessProfile(
        profile_id=UUID(int=1),
        sector="bakery",
        idea="Synthetic bakery business",
        business_stage="operating",
        registered=True,
        documents=documents,
    )

    evidence = Evidence(
        evidence_id="ev1",
        source_id="synthetic_source",
        source_url="https://example.invalid/hardening",
        quote="Synthetic document requirement.",
        retrieved_at=datetime(
            2026, 12, 21, tzinfo=timezone.utc
        ),
    )

    opportunity = Opportunity(
        opportunity_id="test_loan",
        type="loan",
        title="Synthetic Loan",
        provider="Test Provider",
        state="active",
        evidence=[evidence],
        is_demo=True,
        rules=[
            Rule(
                rule_id="r1",
                field="documents",
                operator="document_present",
                expected=label,
                evidence_ids=["ev1"],
            )
        ],
    )

    return profile, opportunity


@pytest.mark.parametrize(
    "label",
    ["", " ", " business_plan ", "x" * 201],
)
@pytest.mark.parametrize(
    "documents",
    [None, []],
)
def test_malformed_document_identifier(
    label,
    documents,
):

    profile, opportunity = make_document_case(
        label,
        documents,
    )

    result = evaluate(profile, opportunity)

    assert result.status == "insufficient_information"
    assert result.checks[0].status == "review_required"
    assert result.missing_documents == []
    assert result.checks[0].expected == label
    assert result.checks[0].evidence_ids == ["ev1"]


@pytest.mark.parametrize(
    "documents,expected_status,check_status",
    [
        (
            None,
            "insufficient_information",
            "unknown",
        ),
        (
            [],
            "potentially_ineligible",
            "fail",
        ),
    ],
)
def test_valid_missing_document(
    documents,
    expected_status,
    check_status,
):

    profile, opportunity = make_document_case(
        "business_plan",
        documents,
    )

    result = evaluate(profile, opportunity)

    assert result.status == expected_status
    assert result.checks[0].status == check_status
    assert result.missing_documents == ["business_plan"]
