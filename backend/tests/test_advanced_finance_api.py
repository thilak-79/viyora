from copy import deepcopy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.db.models import Base
from app.main import create_app

URL = "/api/v1/finance/analysis"
EXAMPLE = {
    "scenario": {
        "principal_lkr": 120000, "annual_interest_rate_pct": 0, "months": 12,
        "monthly_revenue_lkr": 80000, "monthly_cost_lkr": 45000,
    },
    "existing_debt_payment_lkr": 5000,
    "break_even": {
        "monthly_fixed_cost_lkr": 30000,
        "unit_selling_price_lkr": 150, "unit_variable_cost_lkr": 90,
    },
    "capital": {
        "startup_cost_lkr": 200000, "reserve_months": 3,
        "available_capital_lkr": 150000,
    },
    "projection": {"opening_cash_lkr": 150000, "months": 13},
}

@pytest.fixture
def client(tmp_path):
    app = create_app(Settings(
        database_url=f"sqlite:///{tmp_path/'advanced.db'}",
        data_mode="demo", auth_mode="session",
        llm_base_url="", llm_model="", llm_api_key="",
    ))
    Base.metadata.create_all(app.state.engine)
    with TestClient(app) as c:
        yield c

def headers():
    return {"X-Viyora-Session": str(uuid4())}

def test_full_advanced_finance(client):
    res = client.post(URL, headers=headers(), json=EXAMPLE)
    assert res.status_code == 200, res.text
    assert res.headers["cache-control"] == "no-store"
    out = res.json()
    assert out["loan"]["monthly_payment_lkr"] == "10000.00"
    assert out["loan"]["monthly_cash_flow_after_payment_lkr"] == "25000.00"
    assert out["break_even_units"] == 500
    assert out["affordability"]["remaining_cash_lkr"] == "20000.00"
    assert out["affordability"]["total_debt_payment_lkr"] == "15000.00"
    assert out["affordability"]["coverage_ratio"] == "2.33"
    assert out["capital_requirement"]["funding_gap_lkr"] == "185000.00"
    assert out["cash_flow_projection"][0]["closing_cash_lkr"] == "170000.00"
    assert out["cash_flow_projection"][11]["closing_cash_lkr"] == "390000.00"
    assert out["cash_flow_projection"][12]["closing_cash_lkr"] == "420000.00"
    assert out["warnings"] == []
    assert out["assumptions"]["existing_debt_payment_lkr"] == 5000
    assert "not a loan offer" in out["disclaimer"]

def test_unknown_values_remain_unknown(client):
    request = deepcopy(EXAMPLE)
    request["scenario"]["monthly_revenue_lkr"] = None
    request["scenario"]["monthly_cost_lkr"] = None
    request["existing_debt_payment_lkr"] = None
    out = client.post(URL, headers=headers(), json=request).json()
    assert out["loan"]["monthly_cash_flow_after_payment_lkr"] is None
    assert out["affordability"] is None
    assert out["capital_requirement"] is None
    assert out["cash_flow_projection"] == []
    assert len(out["warnings"]) == 3

def test_undefined_break_even_and_negative_cash(client):
    request = deepcopy(EXAMPLE)
    request["break_even"]["unit_selling_price_lkr"] = 90
    request["scenario"]["monthly_revenue_lkr"] = 0
    request["projection"]["opening_cash_lkr"] = 0
    out = client.post(URL, headers=headers(), json=request).json()
    assert out["break_even_units"] is None
    assert out["affordability"]["remaining_cash_lkr"] == "-60000.00"
    assert out["cash_flow_projection"][0]["closing_cash_lkr"] == "-60000.00"
    assert any("Break-even is undefined" in w for w in out["warnings"])

@pytest.mark.parametrize("field,value", [
    ("existing_debt_payment_lkr", -1),
    ("existing_debt_payment_lkr", True),
    ("projection", {"opening_cash_lkr": 0, "months": 121}),
    ("capital", {"startup_cost_lkr": 1, "available_capital_lkr": 0, "reserve_months": -1}),
    ("unexpected", 1),
])
def test_invalid_input(client, field, value):
    request = deepcopy(EXAMPLE)
    request[field] = value
    assert client.post(URL, headers=headers(), json=request).status_code == 422

def test_auth_required(client):
    assert client.post(URL, json=EXAMPLE).status_code == 401
