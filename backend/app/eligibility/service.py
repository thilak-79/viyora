
"""Loan and tender eligibility verification for Viyora."""

from datetime import datetime, timezone
from typing import Literal

from app.schemas.models import (
    BusinessProfile,
    Opportunity,
    EligibilityResult,
    RuleCheck,
)

from app.eligibility.operators import (
    evaluate_rule,
    valid_document_label,
)

EligibilityStatus = Literal[
    "potentially_eligible",
    "potentially_ineligible",
    "insufficient_information",
    "closed",
]


def aggregate_status(
    opportunity: Opportunity,
    checks: list[RuleCheck],
) -> EligibilityStatus:
    """Determine the overall status from mandatory checks."""

    if opportunity.state == "closed":
        return "closed"

    checks_by_id = {
        check.rule_id: check
        for check in checks
    }

    mandatory_statuses = [
        checks_by_id[rule.rule_id].status
        for rule in opportunity.rules
        if rule.mandatory
    ]

    if "fail" in mandatory_statuses:
        return "potentially_ineligible"

    if not mandatory_statuses:
        return "insufficient_information"

    if any(
        status != "pass"
        for status in mandatory_statuses
    ):
        return "insufficient_information"

    return "potentially_eligible"


def evaluate(
    profile: BusinessProfile,
    opportunity: Opportunity,
) -> EligibilityResult:
    """Evaluate a loan or tender using its extracted rules."""

    expired = (
        opportunity.deadline_at is not None
        and opportunity.deadline_at
        <= datetime.now(timezone.utc)
    )

    if opportunity.state == "closed" or expired:
        return EligibilityResult(
            opportunity_id=opportunity.opportunity_id,
            status="closed",
            warnings=[
                "The opportunity is closed or its deadline has passed."
            ],
        )

    checks = []
    missing_documents = []
    warnings = []

    if opportunity.state == "unknown":
        warnings.append(
            "Opportunity availability is unknown; "
            "verify with the issuer."
        )

    if opportunity.is_demo:
        warnings.append(
            "Synthetic demonstration opportunity."
        )

    for rule in opportunity.rules:
        check = evaluate_rule(profile, rule)

        checks.append(check)

        if not rule.mandatory:
            continue

        if check.status == "unknown":
            warnings.append(
                f"Required information is missing: {rule.field}."
            )

        if check.status == "review_required":
            warnings.append(
                f"Manual review required for rule {rule.rule_id}."
            )

        if (
            rule.operator == "document_present"
            and check.status in ("fail", "unknown")
            and valid_document_label(rule.expected)
        ):
            missing_documents.append(rule.expected)



    if not any(rule.mandatory for rule in opportunity.rules):
        warnings.append(
            "No mandatory eligibility requirements were supplied."
        )

    status = aggregate_status(opportunity, checks)

    return EligibilityResult(
        opportunity_id=opportunity.opportunity_id,
        status=status,
        checks=checks,
        missing_documents=sorted(set(missing_documents)),
        warnings=list(dict.fromkeys(warnings)),
    )
