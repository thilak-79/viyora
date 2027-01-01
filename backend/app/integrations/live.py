"""Adapters for teammates' real service modules. No automatic demo fallback."""
from importlib import import_module
import httpx
from pydantic import TypeAdapter
from app.schemas.models import Opportunity, EligibilityResult, FinanceResult, ContextResult

class LiveServices:
    def discover(self, profile, plan):
        out = import_module("app.rag.service").discover(profile, plan)
        return TypeAdapter(list[Opportunity]).validate_python(out)

    def explain_discovery_failure(self, error):
        """Fixed, user-safe text for known causes; never exception text, which may hold URLs."""
        rag, extractor, validators = (import_module(f"app.rag.{name}") for name in ("service", "extractor", "validators"))
        chain = []
        while error is not None and error not in chain:
            chain.append(error)
            error = error.__cause__
        for kind, message in (
            (rag.CorpusNotReadyError, "no verified source documents are indexed."),
            (httpx.TimeoutException, "the AI provider timed out. Try again later."),
            (validators.CitationValidationError, "an extracted quote or rule could not be matched to the source document."),
            (extractor.ExtractionError, "the AI provider did not return usable requirements."),
        ):
            if any(isinstance(item, kind) for item in chain):
                return message
        return None

    def evaluate(self, profile, opportunity):
        out = import_module("app.eligibility.service").evaluate(profile, opportunity)
        return EligibilityResult.model_validate(out)

    def calculate(self, scenario):
        out = import_module("app.financial_engine.service").calculate(scenario)
        return FinanceResult.model_validate(out)

    def enrich(self, profile):
        out = import_module("app.business_intel.service").enrich(profile)
        return ContextResult.model_validate(out)
