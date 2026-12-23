"""Stateless, authenticated calculations through the existing Module 4 engine."""
from decimal import Decimal
from fastapi import APIRouter, Depends, Response

from app.api.deps import owner_hash
from app.financial_engine.analysis import (
    affordability,
    break_even_units,
    capital_requirement,
    project_cash_flow,
)
from app.financial_engine.service import calculate, format_money
from app.schemas.advanced_finance import (
    AdvancedFinanceRequest,
    AdvancedFinanceResponse,
    AffordabilityResult,
    CapitalEstimateResult,
    CashProjectionPoint,
)

router = APIRouter(
    prefix="/api/v1/finance",
    tags=["Financial intelligence"],
    dependencies=[Depends(owner_hash)],
)

def _money_fields(values):
    return {key: None if value is None else format_money(value)
            for key, value in values.items()}

def calculate_advanced_finance(body: AdvancedFinanceRequest) -> AdvancedFinanceResponse:
    scenario = body.scenario
    loan = calculate(scenario)
    # Use the actual reported, cent-rounded installment for supplemental estimates.
    payment = Decimal(loan.monthly_payment_lkr)
    revenue = (None if scenario.monthly_revenue_lkr is None
               else Decimal(scenario.monthly_revenue_lkr))
    cost = (None if scenario.monthly_cost_lkr is None
            else Decimal(scenario.monthly_cost_lkr))
    debt = (None if body.existing_debt_payment_lkr is None
            else Decimal(body.existing_debt_payment_lkr))

    warnings: list[str] = []
    break_even = None
    coverage = None
    capital = None
    projection = []

    if body.break_even is not None:
        b = body.break_even
        break_even = break_even_units(
            Decimal(b.monthly_fixed_cost_lkr),
            Decimal(b.unit_selling_price_lkr),
            Decimal(b.unit_variable_cost_lkr),
        )
        if break_even is None:
            warnings.append("Break-even is undefined: unit selling price must exceed unit variable cost.")

    if revenue is not None and cost is not None and debt is not None:
        coverage = AffordabilityResult.model_validate(
            _money_fields(affordability(revenue, cost, payment, debt))
        )
    else:
        warnings.append(
            "Affordability not assessed: provide monthly revenue, operating expenses "
            "and existing monthly debt payments (zero if none)."
        )

    if body.capital is not None:
        if cost is None:
            warnings.append("Capital requirement not assessed: monthly operating expenses are unknown.")
        else:
            c = body.capital
            capital = CapitalEstimateResult.model_validate(
                _money_fields(capital_requirement(
                    Decimal(c.startup_cost_lkr), cost, c.reserve_months,
                    Decimal(c.available_capital_lkr),
                ))
            )

    if body.projection is not None:
        if revenue is None or cost is None or debt is None:
            warnings.append(
                "Cash projection not assessed: revenue, operating expenses and "
                "existing monthly debt payments must all be supplied."
            )
        else:
            p = body.projection
            balances = project_cash_flow(
                Decimal(p.opening_cash_lkr), revenue, cost + debt,
                payment, p.months, loan_months=scenario.months,
            )
            projection = [
                CashProjectionPoint(month=month, closing_cash_lkr=format_money(balance))
                for month, balance in enumerate(balances, start=1)
            ]

    return AdvancedFinanceResponse(
        assumptions=body,
        loan=loan,
        break_even_units=break_even,
        affordability=coverage,
        capital_requirement=capital,
        cash_flow_projection=projection,
        warnings=warnings,
    )


@router.post("/analysis", response_model=AdvancedFinanceResponse)
def financial_analysis(body: AdvancedFinanceRequest, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return calculate_advanced_finance(body)
