"""Read-only ranking API contracts; shared assessment contracts stay unchanged."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictInt
from app.schemas.models import Contract, Id, Name

OpportunityPreference = Literal["loan", "tender"]


class RankedOpportunityItem(Contract):
    rank: Annotated[StrictInt, Field(ge=1)]
    opportunity_id: Id
    title: Name
    opportunity_type: OpportunityPreference
    eligibility_status: Literal[
        "potentially_eligible", "insufficient_information", "potentially_ineligible"
    ]
    availability: Literal["active", "unknown"]
    mandatory_passed: Annotated[StrictInt, Field(ge=0)]
    mandatory_total: Annotated[StrictInt, Field(ge=0)]
    preferred_type_match: bool | None
    missing_documents: list[str]
    reasons: list[str]


class ExcludedOpportunity(Contract):
    opportunity_id: Id
    reason: Literal["closed", "expired"]


class OpportunityRankingResponse(Contract):
    run_id: UUID
    state: Literal["completed", "partial"]
    data_mode: Literal["demo", "live"]
    assessment_updated_at: AwareDatetime
    as_of: AwareDatetime
    preferred_type: OpportunityPreference | None
    ranked_opportunities: list[RankedOpportunityItem]
    excluded_opportunities: list[ExcludedOpportunity]
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Relative ordering of discovered opportunities, not an approval probability. "
        "Verify availability, eligibility and terms with the issuing authority."
    )
