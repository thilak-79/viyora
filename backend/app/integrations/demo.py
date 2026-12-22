"""Synthetic data adapter for integration only. No real scheme information."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from app.schemas.models import (
    BusinessProfile, DiscoveryPlan, Opportunity, Rule, Evidence, RuleCheck,
    EligibilityResult, FinanceInput, FinanceResult, ContextResult,
)

class DemoServices:
    def discover(self, profile: BusinessProfile, plan: DiscoveryPlan) -> list[Opportunity]:
        retrieved_at = datetime(2026, 12, 21, tzinfo=timezone.utc)
        def make(kind, title, doc):
            id_ = f"demo_{kind}"
            ev1 = Evidence(evidence_id=f"{id_}_ev1", source_id=f"{id_}_source",
                source_url=f"https://example.invalid/{id_}", page=1,
                quote="SYNTHETIC FIXTURE: Registration required.", retrieved_at=retrieved_at)
            ev2 = Evidence(evidence_id=f"{id_}_ev2", source_id=f"{id_}_source",
                source_url=f"https://example.invalid/{id_}", page=1,
                quote=f"SYNTHETIC FIXTURE: {doc} required.", retrieved_at=retrieved_at)
            return Opportunity(opportunity_id=id_, type=kind, title=title, provider="Fictional Demo Provider",
                state="unknown", is_demo=True, evidence=[ev1,ev2], rules=[
                    Rule(rule_id=f"{id_}_r1",field="registered",operator="eq",expected=True,evidence_ids=[ev1.evidence_id]),
                    Rule(rule_id=f"{id_}_r2",field="documents",operator="document_present",expected=doc,evidence_ids=[ev2.evidence_id]),
                ])
        return [make("loan","DEMO: fictional SME loan", "business_plan"),
                make("tender","DEMO: fictional supplier tender", "supplier_registration")]

    def evaluate(self, profile: BusinessProfile, opportunity: Opportunity) -> EligibilityResult:
        # Stub to unblock integration; Option 4 replaces this in live mode.
        checks=[]; missing=[]
        for rule in opportunity.rules:
            actual = getattr(profile, rule.field, None)
            if actual is None:
                status = "unknown"
            elif rule.operator == "eq":
                status = "pass" if actual == rule.expected else "fail"
            elif rule.operator == "document_present" and isinstance(actual, list):
                status = "pass" if rule.expected in actual else "fail"
                if status == "fail":
                    missing.append(str(rule.expected))
            else:
                status = "review_required"
            if rule.field == "registered" and status == "fail":
                missing.append("business_registration")
            checks.append(RuleCheck(rule_id=rule.rule_id, status=status,
                reason=f"Synthetic check: {rule.field} is {status}.",
                evidence_ids=rule.evidence_ids, actual=actual, expected=rule.expected))
        return EligibilityResult(opportunity_id=opportunity.opportunity_id,
            status="insufficient_information", checks=checks, missing_documents=sorted(set(missing)),
            warnings=["Synthetic logic only. No conclusion about a real loan or tender."])

    def calculate(self, scenario: FinanceInput) -> FinanceResult:
        # Transparent fixed-rate fixture implementation. Option 4 owns live calculator.
        p = Decimal(scenario.principal_lkr)
        r = Decimal(str(scenario.annual_interest_rate_pct)) / 1200
        n = scenario.months
        payment = p/n if r == 0 else p*r/(1-(1+r)**(-n))
        total_interest = payment*n-p
        cash = None
        if scenario.monthly_revenue_lkr is not None and scenario.monthly_cost_lkr is not None:
            cash = Decimal(scenario.monthly_revenue_lkr-scenario.monthly_cost_lkr)-payment
        def money(v):
            return str(v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        return FinanceResult(assumptions=scenario, monthly_payment_lkr=money(payment),
            total_interest_lkr=money(total_interest),
            monthly_cash_flow_after_payment_lkr=None if cash is None else money(cash))

    def enrich(self, profile: BusinessProfile) -> ContextResult:
        return ContextResult(warnings=["DEMO ONLY: no verified competitor or regulatory data connected."])
