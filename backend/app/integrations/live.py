"""Adapters for teammates' real service modules. No automatic demo fallback."""
from importlib import import_module
from pydantic import TypeAdapter
from app.schemas.models import Opportunity, EligibilityResult, FinanceResult, ContextResult

class LiveServices:
    def discover(self, profile, plan):
        out = import_module("app.rag.service").discover(profile, plan)
        return TypeAdapter(list[Opportunity]).validate_python(out)

    def evaluate(self, profile, opportunity):
        out = import_module("app.eligibility.service").evaluate(profile, opportunity)
        return EligibilityResult.model_validate(out)

    def calculate(self, scenario):
        out = import_module("app.financial_engine.service").calculate(scenario)
        return FinanceResult.model_validate(out)

    def enrich(self, profile):
        out = import_module("app.business_intel.service").enrich(profile)
        return ContextResult.model_validate(out)
