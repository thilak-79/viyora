
"""Additional deterministic financial analysis for Viyora."""

from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP


CENT = Decimal("0.01")


def validate_nonnegative(**values: Decimal) -> None:
    """Reject invalid, infinite or negative monetary inputs."""

    for name, value in values.items():
        if not isinstance(value, Decimal):
            raise TypeError(f"{name} must be a Decimal")

        if not value.is_finite() or value < 0:
            raise ValueError(
                f"{name} must be finite and nonnegative"
            )


def validate_months(months: int, minimum: int = 1) -> None:
    """Validate a bounded monthly projection period."""

    if type(months) is not int or not minimum <= months <= 600:
        raise ValueError(
            f"months must be between {minimum} and 600"
        )


# 1. Break-even analysis

def break_even_units(
    fixed_cost: Decimal,
    selling_price: Decimal,
    variable_cost: Decimal,
) -> int | None:

    validate_nonnegative(
        fixed_cost=fixed_cost,
        selling_price=selling_price,
        variable_cost=variable_cost,
    )

    contribution = selling_price - variable_cost

    if contribution <= 0:
        return None

    quantity = fixed_cost / contribution

    return int(
        quantity.to_integral_value(rounding=ROUND_CEILING)
    )


# 2. Affordability analysis

def affordability(
    monthly_revenue: Decimal,
    monthly_cost: Decimal,
    monthly_payment: Decimal,
    existing_debt_payment: Decimal = Decimal("0"),
) -> dict[str, Decimal | None]:

    validate_nonnegative(
        monthly_revenue=monthly_revenue,
        monthly_cost=monthly_cost,
        monthly_payment=monthly_payment,
        existing_debt_payment=existing_debt_payment,
    )

    operating_cash = monthly_revenue - monthly_cost

    total_debt_payment = (
        monthly_payment + existing_debt_payment
    )

    remaining_cash = operating_cash - total_debt_payment

    coverage_ratio = None

    if total_debt_payment > 0:
        coverage_ratio = (
            operating_cash / total_debt_payment
        ).quantize(CENT, rounding=ROUND_HALF_UP)

    return {
        "operating_cash_lkr": operating_cash,
        "total_debt_payment_lkr": total_debt_payment,
        "remaining_cash_lkr": remaining_cash,
        "coverage_ratio": coverage_ratio,
    }


# 3. Capital requirement estimation

def capital_requirement(
    startup_cost: Decimal,
    monthly_operating_cost: Decimal,
    reserve_months: int,
    available_capital: Decimal,
) -> dict[str, Decimal]:

    validate_nonnegative(
        startup_cost=startup_cost,
        monthly_operating_cost=monthly_operating_cost,
        available_capital=available_capital,
    )

    validate_months(reserve_months, minimum=0)

    operating_reserve = (
        monthly_operating_cost * reserve_months
    )

    total_required = startup_cost + operating_reserve

    funding_gap = max(
        Decimal("0"),
        total_required - available_capital,
    )

    return {
        "startup_cost_lkr": startup_cost,
        "operating_reserve_lkr": operating_reserve,
        "total_required_lkr": total_required,
        "available_capital_lkr": available_capital,
        "funding_gap_lkr": funding_gap,
    }


# 4. Monthly cash-flow projection


def project_cash_flow(
    opening_cash: Decimal,
    monthly_revenue: Decimal,
    monthly_cost: Decimal,
    monthly_payment: Decimal,
    months: int,
    *,
    loan_months: int | None = None,
) -> list[Decimal]:
    """Project cash balances with optional loan maturity."""

    validate_nonnegative(
        opening_cash=opening_cash,
        monthly_revenue=monthly_revenue,
        monthly_cost=monthly_cost,
        monthly_payment=monthly_payment,
    )

    validate_months(months)

    if loan_months is None:
        loan_months = months
    else:
        validate_months(loan_months, minimum=0)

    operating_cash = monthly_revenue - monthly_cost

    return [
        (
            opening_cash
            + operating_cash * month
            - monthly_payment * min(month, loan_months)
        ).quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )
        for month in range(1, months + 1)
    ]
