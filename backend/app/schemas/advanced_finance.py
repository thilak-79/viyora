"""Additive contracts for stateless Module 4 financial analysis."""
from typing import Annotated
from pydantic import Field, StrictInt, StrictStr, model_validator
from app.schemas.models import AssessmentRequest, Contract, FinanceInput, FinanceResult, Money

class BreakEvenInput(Contract):
    monthly_fixed_cost_lkr: Money
    unit_selling_price_lkr: Money
    unit_variable_cost_lkr: Money

class CapitalEstimateInput(Contract):
    startup_cost_lkr: Money
    reserve_months: Annotated[StrictInt, Field(ge=0, le=120)]
    available_capital_lkr: Money

class CashProjectionInput(Contract):
    opening_cash_lkr: Money
    months: Annotated[StrictInt, Field(ge=1, le=120)]

class AdvancedFinanceRequest(Contract):
    scenario: FinanceInput
    # null means unknown; explicitly enter 0 when there is no existing debt.
    existing_debt_payment_lkr: Money | None = None
    break_even: BreakEvenInput | None = None
    capital: CapitalEstimateInput | None = None
    projection: CashProjectionInput | None = None

class AffordabilityResult(Contract):
    operating_cash_lkr: StrictStr
    total_debt_payment_lkr: StrictStr
    remaining_cash_lkr: StrictStr
    coverage_ratio: StrictStr | None = None

class CapitalEstimateResult(Contract):
    startup_cost_lkr: StrictStr
    operating_reserve_lkr: StrictStr
    total_required_lkr: StrictStr
    available_capital_lkr: StrictStr
    funding_gap_lkr: StrictStr

class CashProjectionPoint(Contract):
    month: StrictInt
    closing_cash_lkr: StrictStr

class AdvancedFinanceResponse(Contract):
    assumptions: AdvancedFinanceRequest
    loan: FinanceResult
    break_even_units: int | None = None
    affordability: AffordabilityResult | None = None
    capital_requirement: CapitalEstimateResult | None = None
    cash_flow_projection: list[CashProjectionPoint] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Illustrative calculations only; not a loan offer or approval. "
        "Revenue, operating costs and existing debt payments are assumed constant. "
        "No additional loan fees, taxes or irregular cash flows are modeled."
    )


class AssessmentWithFinanceRequest(AssessmentRequest):
    advanced_finance: AdvancedFinanceRequest | None = None

    @model_validator(mode="after")
    def matching_scenarios(self):
        if self.advanced_finance is not None and self.scenario != self.advanced_finance.scenario:
            raise ValueError("Advanced finance scenario must match the assessment scenario")
        return self
