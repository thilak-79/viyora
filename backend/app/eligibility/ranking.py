
"""Transparent opportunity ranking for Viyora."""

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from fractions import Fraction
from typing import Literal

from app.schemas.models import (
    Opportunity,
    EligibilityResult,
)

from app.eligibility.service import aggregate_status


Preference = Literal["loan", "tender"]


STATUS_PRIORITY = {
    "potentially_eligible": 0,
    "insufficient_information": 1,
    "potentially_ineligible": 2,
}


@dataclass(frozen=True)
class RankedOpportunity:
    """Internal ranking result, not a shared API model."""

    rank: int
    opportunity_id: str
    title: str
    opportunity_type: str
    eligibility_status: str
    availability: str

    mandatory_passed: int
    mandatory_total: int

    preferred_type_match: bool | None
    missing_documents: tuple[str, ...]
    reasons: tuple[str, ...]


def rank(
    results: list[EligibilityResult],
    opportunities: list[Opportunity],
    *,
    preferred_type: Preference | None = None,
    as_of: datetime | None = None,
) -> list[RankedOpportunity]:
    """Rank opportunities using explicit, ordered criteria."""

    if preferred_type not in (None, "loan", "tender"):
        raise ValueError("Unsupported opportunity preference")

    if as_of is None:
        as_of = datetime.now(timezone.utc)

    if as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")

    opportunity_map = {
        item.opportunity_id: item
        for item in opportunities
    }

    result_map = {
        item.opportunity_id: item
        for item in results
    }

    if len(opportunity_map) != len(opportunities):
        raise ValueError("Duplicate opportunity IDs")

    if len(result_map) != len(results):
        raise ValueError("Duplicate eligibility results")

    if set(opportunity_map) != set(result_map):
        raise ValueError("Opportunity and result IDs must match")

    candidates = []

    for opportunity in opportunities:

        result = result_map[opportunity.opportunity_id]

        # Exclude unavailable opportunities.
        expired = (
            opportunity.deadline_at is not None
            and opportunity.deadline_at <= as_of
        )

        if (
            opportunity.state == "closed"
            or result.status == "closed"
            or expired
        ):
            continue

        rules_by_id = {
            rule.rule_id: rule
            for rule in opportunity.rules
        }

        checks_by_id = {
            check.rule_id: check
            for check in result.checks
        }

        # Ensure that the assessment covers every rule.
        if (
            len(checks_by_id) != len(result.checks)
            or set(checks_by_id) != set(rules_by_id)
        ):
            raise ValueError(
                "Missing, unexpected or duplicate rule checks"
            )

        for rule_id, check in checks_by_id.items():
            rule = rules_by_id[rule_id]

            if set(check.evidence_ids) != set(rule.evidence_ids):
                raise ValueError("Mismatched evidence references")

            if (
                rule.operator == "review_required"
                and check.status != "review_required"
            ):
                raise ValueError("Unsupported rule requires review")

        status = aggregate_status(
            opportunity,
            result.checks,
        )

        if status != result.status:
            raise ValueError("Inconsistent eligibility status")

        mandatory_rules = [
            rule
            for rule in opportunity.rules
            if rule.mandatory
        ]

        mandatory_total = len(mandatory_rules)

        mandatory_passed = sum(
            checks_by_id[rule.rule_id].status == "pass"
            for rule in mandatory_rules
        )

        completion = (
            Fraction(mandatory_passed, mandatory_total)
            if mandatory_total
            else Fraction(0)
        )

        availability_priority = (
            0 if opportunity.state == "active" else 1
        )

        preference_match = (
            None
            if preferred_type is None
            else opportunity.type == preferred_type
        )

        preference_priority = (
            1 if preference_match is False else 0
        )

        sorting_key = (
            STATUS_PRIORITY[status],
            availability_priority,
            preference_priority,
            -completion,
            opportunity.opportunity_id,
        )

        reasons = [
            f"Eligibility: {status.replace('_', ' ')}.",
            f"Availability: {opportunity.state}.",
            (
                f"{mandatory_passed} of {mandatory_total} "
                "mandatory requirements satisfied."
            ),
        ]

        if preference_match is True:
            reasons.append(
                "Matches the preferred opportunity type."
            )

        elif preference_match is False:
            reasons.append(
                "Does not match the preferred opportunity type."
            )

        if result.missing_documents:
            reasons.append(
                "Required documents are missing or unconfirmed."
            )

        ranked = RankedOpportunity(
            rank=0,
            opportunity_id=opportunity.opportunity_id,
            title=opportunity.title,
            opportunity_type=opportunity.type,
            eligibility_status=status,
            availability=opportunity.state,
            mandatory_passed=mandatory_passed,
            mandatory_total=mandatory_total,
            preferred_type_match=preference_match,
            missing_documents=tuple(result.missing_documents),
            reasons=tuple(reasons),
        )

        candidates.append((sorting_key, ranked))

    candidates.sort(key=lambda item: item[0])

    return [
        replace(candidate, rank=position)
        for position, (_, candidate)
        in enumerate(candidates, start=1)
    ]
