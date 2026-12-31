
import pytest
from pydantic import ValidationError

from app.schemas.models import FinanceInput
from app.financial_engine.service import calculate


def test_standard_loan():
    scenario = FinanceInput(
        principal_lkr=1000000,
        annual_interest_rate_pct=12,
        months=36,
        monthly_revenue_lkr=250000,
        monthly_cost_lkr=170000,
    )

    result = calculate(scenario)

    assert result.monthly_payment_lkr == "33214.31"
    assert result.total_interest_lkr == "195715.15"
    assert result.monthly_cash_flow_after_payment_lkr == "46785.69"
    assert result.assumptions == scenario


def test_zero_interest():
    scenario = FinanceInput(
        principal_lkr=120000,
        annual_interest_rate_pct=0,
        months=12,
    )

    result = calculate(scenario)

    assert result.monthly_payment_lkr == "10000.00"
    assert result.total_interest_lkr == "0.00"


def test_missing_cash_flow_information():
    scenario = FinanceInput(
        principal_lkr=120000,
        annual_interest_rate_pct=0,
        months=12,
        monthly_revenue_lkr=50000,
    )

    result = calculate(scenario)

    assert result.monthly_cash_flow_after_payment_lkr is None


def test_negative_cash_flow():
    scenario = FinanceInput(
        principal_lkr=120000,
        annual_interest_rate_pct=0,
        months=12,
        monthly_revenue_lkr=20000,
        monthly_cost_lkr=15000,
    )

    result = calculate(scenario)

    assert result.monthly_cash_flow_after_payment_lkr == "-5000.00"


def test_zero_months_rejected():
    with pytest.raises(ValidationError):
        FinanceInput(
            principal_lkr=100000,
            annual_interest_rate_pct=12,
            months=0,
        )


def test_negative_principal_rejected():
    with pytest.raises(ValidationError):
        FinanceInput(
            principal_lkr=-100000,
            annual_interest_rate_pct=12,
            months=12,
        )


def test_extremely_small_interest_rate():
    scenario = FinanceInput(
        principal_lkr=120000,
        annual_interest_rate_pct=1e-30,
        months=12,
    )

    result = calculate(scenario)

    assert result.monthly_payment_lkr == "10000.00"
    assert result.total_interest_lkr == "0.00"
