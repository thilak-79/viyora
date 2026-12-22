"""Shared, versioned Viyora contracts. Coordinate changes with all owners."""
from datetime import datetime
import math
from typing import Annotated, Literal, Any
from uuid import UUID
from pydantic import (
    BaseModel, ConfigDict, Field, HttpUrl, StrictBool, StrictInt,
    StrictStr, AwareDatetime, field_validator, model_validator,
)

class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

Money = Annotated[StrictInt, Field(ge=0, le=10**12)]
Name = Annotated[StrictStr, Field(min_length=1, max_length=200)]
Text = Annotated[StrictStr, Field(min_length=1, max_length=2000)]
Id = Annotated[StrictStr, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")]

class ProfileInput(Contract):
    business_name: Name | None = None
    sector: Name
    idea: Text
    district: Name | None = None
    business_stage: Literal["idea", "operating"]
    registered: StrictBool | None = None
    capital_lkr: Money | None = None
    loan_request_lkr: Money | None = None
    monthly_revenue_lkr: Money | None = None
    monthly_cost_lkr: Money | None = None
    years_operating: Annotated[float, Field(ge=0, le=300, allow_inf_nan=False)] | None = None
    documents: list[Name] | None = Field(default=None, max_length=100)

class BusinessProfile(ProfileInput):
    profile_id: UUID

class ProfilePatch(Contract):
    business_name: Name | None = None
    sector: Name | None = None
    idea: Text | None = None
    district: Name | None = None
    business_stage: Literal["idea", "operating"] | None = None
    registered: StrictBool | None = None
    capital_lkr: Money | None = None
    loan_request_lkr: Money | None = None
    monthly_revenue_lkr: Money | None = None
    monthly_cost_lkr: Money | None = None
    years_operating: Annotated[float, Field(ge=0, le=300, allow_inf_nan=False)] | None = None
    documents: list[Name] | None = Field(default=None, max_length=100)

class Evidence(Contract):
    evidence_id: Id
    source_id: Id
    source_url: HttpUrl
    page: Annotated[StrictInt, Field(ge=1)] | None = None
    quote: Text
    retrieved_at: AwareDatetime
    section: Name | None = None

class Rule(Contract):
    rule_id: Id
    field: Name
    operator: Literal["eq", "gte", "lte", "in", "contains", "document_present", "review_required"]
    expected: Any
    mandatory: StrictBool = True
    evidence_ids: list[Id] = Field(min_length=1, max_length=30)
    @model_validator(mode="after")
    def validate_operator(self):
        if self.operator == "review_required":
            return self
        if self.field not in ProfileInput.model_fields:
            raise ValueError("Unsupported profile field; use review_required with evidence")
        if self.operator in ("gte","lte"):
            if type(self.expected) not in (int,float) or not math.isfinite(self.expected):
                raise ValueError("Numeric operator requires a finite numeric expected value")
        if self.operator == "in" and not isinstance(self.expected,list):
            raise ValueError("in requires list of allowed values")
        if self.operator == "document_present" and (self.field!="documents" or not isinstance(self.expected,str)):
            raise ValueError("document_present requires documents field and document label")
        return self

class Opportunity(Contract):
    opportunity_id: Id
    type: Literal["loan", "tender"]
    title: Name
    provider: Name
    state: Literal["active", "closed", "unknown"]
    deadline_at: AwareDatetime | None = None
    rules: list[Rule] = Field(default_factory=list, max_length=100)
    evidence: list[Evidence] = Field(min_length=1, max_length=200)
    is_demo: StrictBool = False
    @model_validator(mode="after")
    def validate_references(self):
        ev_ids = {e.evidence_id for e in self.evidence}
        if len(ev_ids) != len(self.evidence):
            raise ValueError("Duplicate evidence IDs")
        if len({r.rule_id for r in self.rules}) != len(self.rules):
            raise ValueError("Duplicate rule IDs")
        for rule in self.rules:
            if not set(rule.evidence_ids) <= ev_ids:
                raise ValueError("Rule evidence reference does not exist")
        return self

class RuleCheck(Contract):
    rule_id: Id
    status: Literal["pass", "fail", "unknown", "review_required"]
    reason: Text
    evidence_ids: list[Id]
    actual: Any = None
    expected: Any = None

class EligibilityResult(Contract):
    opportunity_id: Id
    status: Literal["potentially_eligible", "potentially_ineligible", "insufficient_information", "closed"]
    checks: list[RuleCheck] = Field(default_factory=list)
    missing_documents: list[Name] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

class FinanceInput(Contract):
    principal_lkr: Annotated[StrictInt, Field(gt=0, le=10**12)]
    annual_interest_rate_pct: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
    months: Annotated[StrictInt, Field(ge=1, le=600)]
    monthly_revenue_lkr: Money | None = None
    monthly_cost_lkr: Money | None = None

class FinanceResult(Contract):
    assumptions: FinanceInput
    monthly_payment_lkr: StrictStr
    total_interest_lkr: StrictStr
    monthly_cash_flow_after_payment_lkr: StrictStr | None = None
    disclaimer: str = "Illustrative fixed-rate calculation; not a loan offer or approval."

class ReadinessStep(Contract):
    step_id: Id
    action: Text
    state: Literal["completed", "missing", "needs_review"]
    source_url: HttpUrl | None = None
    retrieved_at: AwareDatetime | None = None

class Competitor(Contract):
    name: Name
    category: Name
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]
    source_url: HttpUrl
    retrieved_at: AwareDatetime | None = None

class ContextResult(Contract):
    readiness: list[ReadinessStep] = Field(default_factory=list)
    competitors: list[Competitor] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

class DiscoveryPlan(Contract):
    loan_query: Name
    tender_query: Name

class AssessmentRequest(Contract):
    profile_id: UUID
    scenario: FinanceInput | None = None

RunState = Literal["queued", "running", "completed", "partial", "failed"]

class AssessmentResponse(Contract):
    run_id: UUID
    profile_id: UUID
    state: RunState
    data_mode: Literal["demo", "live"]
    results: list[EligibilityResult] = Field(default_factory=list)
    opportunities: list[Opportunity] = Field(default_factory=list)
    financial_scenarios: list[FinanceResult] = Field(default_factory=list)
    readiness: list[ReadinessStep] = Field(default_factory=list)
    competitors: list[Competitor] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    trace: list[str] = Field(default_factory=list)
    planner: str | None = None
    node_timings_ms: dict[str, float] = Field(default_factory=dict)
    workflow_duration_ms: float | None = Field(default=None, ge=0)
    created_at: AwareDatetime
    updated_at: AwareDatetime
    disclaimer: str = "Preliminary decision support only. Verify terms and eligibility with the relevant issuing authority."

class Accepted(Contract):
    run_id: UUID
    state: RunState
