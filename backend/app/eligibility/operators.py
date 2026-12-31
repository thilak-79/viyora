
"""Deterministic evaluation of individual eligibility rules."""

import math
from typing import Any, Literal

from app.schemas.models import (
    BusinessProfile,
    ProfileInput,
    Rule,
    RuleCheck,
)


CheckStatus = Literal[
    "pass",
    "fail",
    "unknown",
    "review_required",
]


def is_number(value: Any) -> bool:
    """Accept finite numbers, but never booleans."""

    return (
        type(value) is int
        or (
            type(value) is float
            and math.isfinite(value)
        )
    )


def compatible(actual: Any, expected: Any) -> bool:
    """Determine whether two scalar values can be compared."""

    if type(actual) is bool:
        return type(expected) is bool

    if is_number(actual):
        return is_number(expected)

    if isinstance(actual, str):
        return isinstance(expected, str)

    return False


def valid_document_label(value: Any) -> bool:
    """Check whether a document identifier is well formed."""

    return (
        isinstance(value, str)
        and 1 <= len(value) <= 200
        and value == value.strip()
        and bool(value.strip())
    )


def apply_operator(
    operator: str,
    actual: Any,
    expected: Any,
) -> bool | None:
    """Return True, False, or None for unsupported comparisons."""

    # Equality comparison
    if operator == "eq":
        if not compatible(actual, expected):
            return None

        return actual == expected

    # Numerical comparisons
    if operator in ("gte", "lte"):
        if not is_number(actual) or not is_number(expected):
            return None

        if operator == "gte":
            return actual >= expected

        return actual <= expected

    # Allowed-value membership
    if operator == "in":
        if not isinstance(expected, list) or not expected:
            return None

        if not all(
            compatible(actual, item)
            for item in expected
        ):
            return None

        return actual in expected

    # Document presence and containment
    if operator in ("contains", "document_present"):

        if (
            operator == "document_present"
            and not valid_document_label(expected)
        ):
            return None

        if not isinstance(expected, str) or not expected.strip():
            return None

        if isinstance(actual, list):
            if not all(isinstance(item, str) for item in actual):
                return None

            return expected in actual

        if operator == "contains" and isinstance(actual, str):
            return expected in actual

        return None

    # Unsupported operator
    return None


def evaluate_rule(
    profile: BusinessProfile,
    rule: Rule,
) -> RuleCheck:
    """Evaluate one rule while preserving its source evidence."""

    supported_field = rule.field in ProfileInput.model_fields

    actual = (
        getattr(profile, rule.field)
        if supported_field
        else None
    )

    status: CheckStatus

    # 1. Explicit manual review
    if rule.operator == "review_required":
        status = "review_required"
        reason = "This requirement needs manual interpretation."

    # 2. Unsupported profile field
    elif not supported_field:
        status = "review_required"
        reason = "The required profile field is unsupported."

    # 3. Validate the document identifier first
    elif (
        rule.operator == "document_present"
        and not valid_document_label(rule.expected)
    ):
        status = "review_required"
        reason = "The required document identifier is invalid."

    # 4. Check for missing applicant information
    elif actual is None:
        status = "unknown"
        reason = f"No information was provided for {rule.field}."

    # 5. Evaluate the requirement
    else:
        matched = apply_operator(
            rule.operator,
            actual,
            rule.expected,
        )

        if matched is None:
            status = "review_required"
            reason = (
                "The operator or value types cannot "
                "be safely evaluated."
            )

        elif matched:
            status = "pass"
            reason = f"The supplied {rule.field} satisfies the rule."

        else:
            status = "fail"
            reason = (
                f"The supplied {rule.field} "
                "does not satisfy the rule."
            )

    return RuleCheck(
        rule_id=rule.rule_id,
        status=status,
        reason=reason,
        evidence_ids=list(rule.evidence_ids),
        actual=actual,
        expected=rule.expected,
    )
