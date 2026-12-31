
"""Versioned synthetic regression fixtures for Module 4."""

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import pytest

from app.schemas.models import (
    FinanceInput,
    BusinessProfile,
    Evidence,
    Opportunity,
    Rule,
)

from app.financial_engine.service import calculate
from app.eligibility.service import evaluate


FIXTURE_PATH = (
    Path(__file__).parent
    / "fixtures"
    / "module4_v1.json"
)

DATA = json.loads(
    FIXTURE_PATH.read_text(encoding="utf-8")
)


@pytest.mark.parametrize(
    "case",
    DATA["financial_cases"],
    ids=lambda case: case["case_id"],
)
def test_financial_fixture(case):

    scenario = FinanceInput.model_validate(
        case["input"]
    )

    result = calculate(scenario).model_dump()

    for field, expected in case["expected"].items():
        assert result[field] == expected


@pytest.mark.parametrize(
    "case",
    DATA["eligibility_cases"],
    ids=lambda case: case["case_id"],
)
def test_eligibility_fixture(case):

    profile = BusinessProfile(
        profile_id=UUID(int=1),
        sector="bakery",
        idea="Synthetic bakery business",
        business_stage="operating",
        registered=case["registered"],
        documents=case["documents"],
    )

    evidence = Evidence(
        evidence_id="ev1",
        source_id="synthetic_source",
        source_url="https://example.invalid/module4",
        quote=(
            "Synthetic fixture: registration and "
            "a business plan are required."
        ),
        retrieved_at=datetime(
            2026, 12, 21,
            tzinfo=timezone.utc
        ),
    )

    opportunity = Opportunity(
        opportunity_id="synthetic_loan",
        title="Synthetic SME Loan",
        provider="Synthetic Provider",
        type="loan",
        state="active",
        is_demo=True,
        evidence=[evidence],
        rules=[
            Rule(
                rule_id="registration",
                field="registered",
                operator="eq",
                expected=True,
                evidence_ids=["ev1"],
            ),
            Rule(
                rule_id="plan",
                field="documents",
                operator="document_present",
                expected="business_plan",
                evidence_ids=["ev1"],
            ),
        ],
    )

    result = evaluate(profile, opportunity)

    assert result.status == case["expected_status"]

    assert (
        result.missing_documents
        == case["missing_documents"]
    )
