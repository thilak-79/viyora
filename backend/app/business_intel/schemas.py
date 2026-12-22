from typing import Optional
from pydantic import BaseModel


class ReadinessStep(BaseModel):
    step_id: str
    action: str
    state: str  # needs_review | confirmed | not_applicable
    source_url: Optional[str] = None
    retrieved_at: Optional[str] = None
    institution: Optional[str] = None


class Competitor(BaseModel):
    name: str
    category: str
    lat: float
    lon: float
    distance_m: int
    source_url: str  # attribution, never empty


class CompetitorSummary(BaseModel):
    radius_m: int
    observed_count: int
    density_level: str  # low | medium | high (descriptive only)
    note: str


class EnrichResult(BaseModel):
    readiness: list[ReadinessStep]
    competitors: list[Competitor]
    competitor_summary: Optional[CompetitorSummary] = None
    warnings: list[str]
