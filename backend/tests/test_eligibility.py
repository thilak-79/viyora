
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.schemas.models import (
    BusinessProfile,
    Evidence,
    Opportunity,
    Rule,
)

from app.eligibility.operators import evaluate_rule
from app.eligibility.service import evaluate


@pytest.fixture
def profile():
    return BusinessProfile(
        profile_id=uuid4(),
        business_name="Test Bakery",
        sector="bakery",
        idea="Produce and supply bakery products",
        district="Kandy",
        business_stage="operating",
        registered=True,
        capital_lkr=500000,
        loan_request_lkr=1000000,
        years_operating=3,
        documents=["business_plan"],
    )


def make_rule(
    field,
    operator,
    expected,
    mandatory=True,
    rule_id="r1",
):
    return Rule(
        rule_id=rule_id,
        field=field,
        operator=operator,
        expected=expected,
        mandatory=mandatory,
        evidence_ids=["ev1"],
    )


def make_opportunity(rules, **kwargs):
    evidence = Evidence(
        evidence_id="ev1",
        source_id="source1",
        source_url="https://example.invalid/test",
        page=1,
        quote="Synthetic eligibility requirement.",
        retrieved_at=datetime(
            2026, 12, 21, tzinfo=timezone.utc
        ),
    )

    data = {
        "opportunity_id": "test_opportunity",
        "type": "loan",
        "title": "Synthetic SME Loan",
        "provider": "Test Provider",
        "state": "active",
        "rules": rules,
        "evidence": [evidence],
        "is_demo": True,
    }

    data.update(kwargs)

    return Opportunity(**data)


@pytest.mark.parametrize(
    "field,operator,expected,status",
    [
        ("registered", "eq", True, "pass"),
        ("registered", "eq", False, "fail"),
        ("registered", "eq", 1, "review_required"),
        ("years_operating", "gte", 3, "pass"),
        ("years_operating", "gte", 4, "fail"),
        ("capital_lkr", "lte", 500000, "pass"),
        ("capital_lkr", "lte", 400000, "fail"),
        ("district", "in", ["Kandy", "Galle"], "pass"),
        ("district", "in", ["Colombo"], "fail"),
        ("sector", "contains", "bakery", "pass"),
        ("documents", "contains", "business_plan", "pass"),
        ("documents", "document_present", "business_plan", "pass"),
        ("documents", "document_present", "tax_certificate", "fail"),
        ("registered", "gte", 1, "review_required"),
    ],
)
def test_rule_operators(
    profile,
    field,
    operator,
    expected,
    status,
):
    rule = make_rule(field, operator, expected)

    result = evaluate_rule(profile, rule)

    assert result.status == status
    assert result.rule_id == rule.rule_id
    assert result.evidence_ids == rule.evidence_ids
    assert result.expected == expected


def test_missing_registration(profile):
    profile = profile.model_copy(
        update={"registered": None}
    )

    rule = make_rule("registered", "eq", True)

    result = evaluate_rule(profile, rule)

    assert result.status == "unknown"
    assert result.actual is None


def test_manual_review(profile):
    rule = make_rule(
        "credit_history",
        "review_required",
        "Bank discretion",
    )

    result = evaluate_rule(profile, rule)

    assert result.status == "review_required"


def test_potentially_eligible(profile):
    opportunity = make_opportunity([
        make_rule("registered", "eq", True),
    ])

    result = evaluate(profile, opportunity)

    assert result.status == "potentially_eligible"


def test_potentially_ineligible(profile):
    opportunity = make_opportunity([
        make_rule("capital_lkr", "gte", 1000000),
    ])

    result = evaluate(profile, opportunity)

    assert result.status == "potentially_ineligible"


def test_insufficient_information(profile):
    profile = profile.model_copy(
        update={"registered": None}
    )

    opportunity = make_opportunity([
        make_rule("registered", "eq", True),
    ])

    result = evaluate(profile, opportunity)

    assert result.status == "insufficient_information"


def test_fail_overrides_unknown(profile):
    profile = profile.model_copy(
        update={"registered": None}
    )

    opportunity = make_opportunity([
        make_rule(
            "registered", "eq", True,
            rule_id="r1",
        ),
        make_rule(
            "capital_lkr", "gte", 1000000,
            rule_id="r2",
        ),
    ])

    result = evaluate(profile, opportunity)

    assert result.status == "potentially_ineligible"
    assert len(result.checks) == 2


def test_optional_failure_does_not_block(profile):
    opportunity = make_opportunity([
        make_rule(
            "registered", "eq", True,
            rule_id="r1",
        ),
        make_rule(
            "capital_lkr", "gte", 1000000,
            mandatory=False,
            rule_id="r2",
        ),
    ])

    result = evaluate(profile, opportunity)

    assert result.status == "potentially_eligible"
    assert result.checks[1].status == "fail"


def test_missing_document(profile):
    opportunity = make_opportunity([
        make_rule(
            "documents",
            "document_present",
            "tax_certificate",
        ),
    ])

    result = evaluate(profile, opportunity)

    assert result.status == "potentially_ineligible"
    assert result.missing_documents == ["tax_certificate"]


def test_unknown_document_information(profile):
    profile = profile.model_copy(
        update={"documents": None}
    )

    opportunity = make_opportunity([
        make_rule(
            "documents",
            "document_present",
            "tax_certificate",
        ),
    ])

    result = evaluate(profile, opportunity)

    assert result.status == "insufficient_information"
    assert result.missing_documents == ["tax_certificate"]
    assert result.checks[0].status == "unknown"


def test_no_mandatory_rules(profile):
    opportunity = make_opportunity([])

    result = evaluate(profile, opportunity)

    assert result.status == "insufficient_information"


def test_closed_opportunity(profile):
    opportunity = make_opportunity(
        [],
        state="closed",
    )

    result = evaluate(profile, opportunity)

    assert result.status == "closed"


def test_expired_tender(profile):
    opportunity = make_opportunity(
        [],
        type="tender",
        deadline_at=datetime(
            2020, 1, 1, tzinfo=timezone.utc
        ),
    )

    result = evaluate(profile, opportunity)

    assert result.status == "closed"


def test_tender_eligibility(profile):
    opportunity = make_opportunity(
        [
            make_rule("registered", "eq", True),
        ],
        type="tender",
    )

    result = evaluate(profile, opportunity)

    assert result.status == "potentially_eligible"


def test_orchestrator_compatibility(profile):
    from app.agents.graph import validated_result

    opportunity = make_opportunity([
        make_rule("registered", "eq", True),
    ])

    result = evaluate(profile, opportunity)

    validated = validated_result(opportunity, result)

    assert validated.status == result.status
    assert validated.checks == result.checks
