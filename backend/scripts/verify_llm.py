from uuid import uuid4

from app.config import Settings
from app.schemas.models import BusinessProfile
from app.agents.planner import plan_discovery

settings = Settings()

profile = BusinessProfile(
    profile_id=uuid4(),
    sector="bakery",
    idea="Start a small bakery business in Sri Lanka",
    business_stage="idea"
)

plan, planner, warnings = plan_discovery(
    profile,
    settings
)

print("Planner:", planner)
print("Loan Query:", plan.loan_query)
print("Tender Query:", plan.tender_query)
print("Warnings:", warnings)

assert planner.startswith("llm:"), "LLM fallback was used"

print("PASS: Gemini-powered planner is working!")