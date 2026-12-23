
"""Deterministic financial calculations for Viyora."""

from decimal import Decimal, ROUND_HALF_UP, localcontext

from app.schemas.models import FinanceInput, FinanceResult



def format_money(value: Decimal) -> str:
    """Format monetary values without negative zero."""

    rounded = value.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    if rounded.is_zero():
        rounded = rounded.copy_abs()

    return str(rounded)



def calculate(scenario: FinanceInput) -> FinanceResult:
    """Calculate a fixed-rate monthly loan repayment."""

    with localcontext() as ctx:
        ctx.prec = 50

        principal = Decimal(scenario.principal_lkr)

        monthly_rate = (
            Decimal(str(scenario.annual_interest_rate_pct))
            / Decimal("1200")
        )

        months = scenario.months

        # Calculate monthly repayment.
        if monthly_rate == 0:
            monthly_payment = principal / months
            total_interest = Decimal("0")
        else:
            discount_factor = Decimal("1") / (
                Decimal("1") + monthly_rate
            )

            annuity_factor = sum(
                discount_factor ** k
                for k in range(1, months + 1)
            )

            monthly_payment = principal / annuity_factor

            total_interest = max(
                Decimal("0"),
                monthly_payment * months - principal,
            )

        # Calculate cash flow only when both inputs are known.
        cash_flow = None

        if (
            scenario.monthly_revenue_lkr is not None
            and scenario.monthly_cost_lkr is not None
        ):
            cash_flow = (
                Decimal(scenario.monthly_revenue_lkr)
                - Decimal(scenario.monthly_cost_lkr)
                - monthly_payment
            )

        return FinanceResult(
            assumptions=scenario,
            monthly_payment_lkr=format_money(monthly_payment),
            total_interest_lkr=format_money(total_interest),
            monthly_cash_flow_after_payment_lkr=(
                None
                if cash_flow is None
                else format_money(cash_flow)
            ),
        )
