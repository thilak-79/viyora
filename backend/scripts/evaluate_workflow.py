"""Offline regression benchmark. Labels describe fictional rules, not real eligibility."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from uuid import uuid4
from app.agents.graph import build_graph
from app.config import Settings
from app.integrations.demo import DemoServices
from app.schemas.models import BusinessProfile, FinanceInput

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "backend/evaluation/demo_cases.json"
FIXTURES = ROOT / "data/fixtures"

def evaluate():
    settings = Settings(_env_file=None, app_env="local", auth_mode="session",
                        database_url="sqlite://", data_mode="demo",
                        llm_base_url="", llm_model="", llm_api_key="")
    graph = build_graph(settings, DemoServices())
    profile = json.loads((FIXTURES / "profile.json").read_text(encoding="utf-8"))
    scenario = FinanceInput.model_validate_json((FIXTURES / "scenario.json").read_text(encoding="utf-8"))
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        start = perf_counter()
        state = graph.invoke({
            "profile": BusinessProfile(profile_id=uuid4(), **{
                **profile, "registered":case["registered"], "documents":case["documents"]}),
            "scenario":scenario, "warnings":[], "failures":[], "trace":[]
        })
        actual = {x.opportunity_id:x.status for x in state["results"]}
        missing = {x.opportunity_id:sorted(x.missing_documents) for x in state["results"]}
        finance = state["financial_scenarios"]
        checks = {
            "eligibility": actual == case["expected"],
            "missing_documents": missing == case["missing"],
            "trace": state["trace"] == ["plan_discovery","discover","validate_evidence",
                "verify_eligibility","financial_scenario","business_context","compose_report"],
            "demo_only": len(state["opportunities"]) == 2 and all(x.is_demo for x in state["opportunities"]),
            "finance": len(finance) == 1 and finance[0].monthly_payment_lkr == "10000.00"
                and finance[0].total_interest_lkr == "0.00"
                and finance[0].monthly_cash_flow_after_payment_lkr == "25000.00",
            "completed": state["state"] == "completed" and not state["failures"],
            "planner": state["planner"] == "deterministic-v1",
        }
        rows.append({"id":case["id"], "expected":case["expected"], "actual":actual,
                     "checks":checks, "passed":all(checks.values()),
                     "duration_ms":round((perf_counter()-start)*1000,2)})
    passed = sum(row["passed"] for row in rows)
    return {"benchmark":"synthetic-demo-v1", "synthetic":True, "external_services":False,
            "count":len(rows), "passed":passed, "failed":len(rows)-passed,
            "pass_rate_pct":round(passed/len(rows)*100,2) if rows else 0, "cases":rows}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT/"docs/demo_evaluation_results.json")
    args = parser.parse_args()
    report = evaluate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(f"Demo evaluation: {report['passed']}/{report['count']} passed ({report['pass_rate_pct']}%)")
    print(f"Report: {args.output}")
    return 0 if report["count"] and not report["failed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
