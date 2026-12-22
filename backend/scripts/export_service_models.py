import json
from pathlib import Path

from app.schemas.models import (
    BusinessProfile,
    DiscoveryPlan,
    Opportunity,
    EligibilityResult,
    FinanceInput,
    FinanceResult,
    ContextResult
)

models = [
    BusinessProfile,
    DiscoveryPlan,
    Opportunity,
    EligibilityResult,
    FinanceInput,
    FinanceResult,
    ContextResult
]

schemas = {
    model.__name__: model.model_json_schema()
    for model in models
}

output = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "service_models.json"
)

output.write_text(
    json.dumps(schemas, indent=2),
    encoding="utf-8"
)

print("Service model schemas exported:", output)
print("Total models:", len(schemas))