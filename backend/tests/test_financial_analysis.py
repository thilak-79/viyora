
from decimal import Decimal

import pytest

from app.financial_engine.analysis import (
    break_even_units,
    affordability,
    capital_requirement,
    project_cash_flow,
)


D = Decimal


def test_break_even():
    assert break_even_units(
        fixed_cost=D("60000"),
        selling_price=D("200"),
        variable_cost=D("120"),
    ) == 750


def test_break_even_rounds_up():
    assert break_even_units(
        fixed_cost=D("60001"),
        selling_price=D("200"),
        variable_cost=D("120"),
    ) == 751


def test_no_positive_contribution():
    assert break_even_units(
        fixed_cost=D("60000"),
        selling_price=D("100"),
        variable_cost=D("120"),
    ) is None


def test_affordability():
    result = affordability(
        monthly_revenue=D("250000"),
        monthly_cost=D("170000"),
        monthly_payment=D("33214.31"),
    )

    assert result["coverage_ratio"] == D("2.41")
    assert result["remaining_cash_lkr"] == D("46785.69")


def test_affordability_without_debt():
    result = affordability(
        monthly_revenue=D("100000"),
        monthly_cost=D("60000"),
        monthly_payment=D("0"),
    )

    assert result["coverage_ratio"] is None
    assert result["remaining_cash_lkr"] == D("40000")


def test_capital_requirement():
    result = capital_requirement(
        startup_cost=D("750000"),
        monthly_operating_cost=D("170000"),
        reserve_months=3,
        available_capital=D("500000"),
    )

    assert result["total_required_lkr"] == D("1260000")
    assert result["funding_gap_lkr"] == D("760000")


def test_sufficient_capital():
    result = capital_requirement(
        startup_cost=D("100000"),
        monthly_operating_cost=D("20000"),
        reserve_months=2,
        available_capital=D("200000"),
    )

    assert result["funding_gap_lkr"] == D("0")


def test_cash_flow_projection():
    result = project_cash_flow(
        opening_cash=D("100000"),
        monthly_revenue=D("250000"),
        monthly_cost=D("170000"),
        monthly_payment=D("33214.31"),
        months=12,
    )

    assert len(result) == 12
    assert result[0] == D("146785.69")
    assert result[-1] == D("661428.28")


def test_negative_cash_balance():
    result = project_cash_flow(
        opening_cash=D("10000"),
        monthly_revenue=D("20000"),
        monthly_cost=D("25000"),
        monthly_payment=D("5000"),
        months=2,
    )

    assert result == [D("0.00"), D("-10000.00")]


def test_invalid_negative_cost():
    with pytest.raises(ValueError):
        break_even_units(
            fixed_cost=D("-1000"),
            selling_price=D("200"),
            variable_cost=D("120"),
        )


def test_invalid_projection_duration():
    with pytest.raises(ValueError):
        project_cash_flow(
            opening_cash=D("100000"),
            monthly_revenue=D("50000"),
            monthly_cost=D("30000"),
            monthly_payment=D("10000"),
            months=0,
        )
