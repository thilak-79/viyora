
from datetime import datetime, timezone
from uuid import UUID

import pytest

from app.schemas.models import (
    BusinessProfile,
    Evidence,
    Opportunity,
    Rule,
)

from app.eligibility.service import evaluate
from app.eligibility.ranking import rank


def make_candidate(
    opportunity_id,
    registered=True,
    kind="loan",
    state="active",
):
    profile = BusinessProfile(
        profile_id=UUID(int=1),
        sector="bakery",
        idea="Bakery production",
        business_stage="operating",
        registered=registered,
    )

    evidence = Evidence(
        evidence_id="ev1",
        source_id="source1",
        source_url="https://example.invalid/test",
        quote="Synthetic registration requirement.",
        retrieved_at=datetime(
            2026, 12, 21, tzinfo=timezone.utc
        ),
    )

    rule = Rule(
        rule_id="r1",
        field="registered",
        operator="eq",
        expected=True,
        evidence_ids=["ev1"],
    )

    opportunity = Opportunity(
        opportunity_id=opportunity_id,
        title=f"Synthetic {kind}",
        provider="Test Provider",
        type=kind,
        state=state,
        evidence=[evidence],
        rules=[rule],
        is_demo=True,
    )

    result = evaluate(profile, opportunity)

    return opportunity, result


def rank_candidates(candidates, **kwargs):
    return rank(
        results=[result for _, result in candidates],
        opportunities=[opp for opp, _ in candidates],
        **kwargs,
    )


def test_eligibility_priority():
    candidates = [
        make_candidate("failed", registered=False),
        make_candidate("unknown", registered=None),
        make_candidate("eligible", registered=True),
    ]

    ranked = rank_candidates(candidates)

    assert [x.opportunity_id for x in ranked] == [
        "eligible",
        "unknown",
        "failed",
    ]


def test_availability_priority():
    candidates = [
        make_candidate("a", state="unknown"),
        make_candidate("b", state="active"),
    ]

    ranked = rank_candidates(candidates)

    assert ranked[0].opportunity_id == "b"


def test_preferred_opportunity_type():
    candidates = [
        make_candidate("loan_a", kind="loan"),
        make_candidate("tender_a", kind="tender"),
    ]

    ranked = rank_candidates(
        candidates,
        preferred_type="tender",
    )

    assert ranked[0].opportunity_type == "tender"
    assert ranked[0].preferred_type_match is True


def test_preference_cannot_override_eligibility():
    candidates = [
        make_candidate(
            "loan_a",
            kind="loan",
            registered=False,
        ),
        make_candidate(
            "tender_a",
            kind="tender",
            registered=True,
        ),
    ]

    ranked = rank_candidates(
        candidates,
        preferred_type="loan",
    )

    assert ranked[0].opportunity_id == "tender_a"


def test_closed_opportunity_excluded():
    candidates = [
        make_candidate("closed_a", state="closed"),
        make_candidate("active_a", state="active"),
    ]

    ranked = rank_candidates(candidates)

    assert len(ranked) == 1
    assert ranked[0].opportunity_id == "active_a"


def test_expired_opportunity_excluded():
    opportunity, result = make_candidate("expired")

    opportunity = opportunity.model_copy(
        update={
            "deadline_at": datetime(
                2026, 1, 1, tzinfo=timezone.utc
            )
        }
    )

    ranked = rank_candidates(
        [(opportunity, result)],
        as_of=datetime(
            2026, 12, 23, tzinfo=timezone.utc
        ),
    )

    assert ranked == []


def test_deterministic_tie_breaking():
    candidates = [
        make_candidate("b"),
        make_candidate("a"),
    ]

    ranked = rank_candidates(candidates)

    assert [x.opportunity_id for x in ranked] == [
        "a", "b"
    ]

    assert [x.rank for x in ranked] == [1, 2]


def test_ranking_explanations():
    ranked = rank_candidates([
        make_candidate("loan_a")
    ])

    assert ranked[0].mandatory_passed == 1
    assert ranked[0].mandatory_total == 1
    assert len(ranked[0].reasons) >= 3


def test_mismatched_opportunity_ids_rejected():
    opportunity, result = make_candidate("original")

    result = result.model_copy(
        update={"opportunity_id": "different"}
    )

    with pytest.raises(ValueError):
        rank_candidates([(opportunity, result)])


def test_incomplete_rule_checks_rejected():
    opportunity, result = make_candidate("loan_a")

    result = result.model_copy(
        update={"checks": []}
    )

    with pytest.raises(ValueError):
        rank_candidates([(opportunity, result)])


def test_empty_opportunities():
    assert rank([], []) == []


def test_requirement_completion_priority():
    opp_a, result_a = make_candidate(
        "a", registered=None
    )

    opp_b, _ = make_candidate(
        "b", registered=None
    )

    extra_rule = Rule(
        rule_id="r2",
        field="sector",
        operator="eq",
        expected="bakery",
        evidence_ids=["ev1"],
    )

    opp_b = opp_b.model_copy(
        update={"rules": [*opp_b.rules, extra_rule]}
    )

    profile = BusinessProfile(
        profile_id=UUID(int=1),
        sector="bakery",
        idea="Bakery production",
        business_stage="operating",
        registered=None,
    )

    result_b = evaluate(profile, opp_b)

    ranked = rank_candidates([
        (opp_a, result_a),
        (opp_b, result_b),
    ])

    assert ranked[0].opportunity_id == "b"
    assert ranked[0].mandatory_passed == 1
    assert ranked[0].mandatory_total == 2
