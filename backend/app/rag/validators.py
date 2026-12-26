"""Evidence, citation, and opportunity validation for Module 3.

Verifies every extracted Opportunity, Rule, and Evidence record against
authoritative ingestion/chunk metadata and actual source text so hallucinated
quotes, URLs, page numbers, or unsupported rules are never emitted.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

from app.schemas.models import Evidence, Opportunity, ProfileInput, Rule

SUPPORTED_OPERATORS = frozenset({
    "eq",
    "gte",
    "lte",
    "in",
    "contains",
    "document_present",
    "review_required",
})

SOFT_MANDATORY_MARKERS = (
    "optional",
    "if applicable",
    "preferable",
    "desirable",
    "may submit",
    "alternatively",
    "exempt",
    "subject to",
    "unless",
)


class CitationValidationError(ValueError):
    """Raised when extracted evidence or rules fail strict citation validation."""


@dataclass(frozen=True)
class TrustedSourceRecord:
    """Authoritative metadata from ingestion/DB for one source document."""

    source_id: str
    canonical_url: str
    file_type: str  # "pdf" or "html"
    retrieved_at: datetime
    status: str
    page_count: int | None = None


@dataclass(frozen=True)
class TrustedChunkRecord:
    """Authoritative chunk text and location metadata."""

    chunk_id: str
    source_id: str
    page: int | None
    section: str | None
    text: str


@dataclass
class ValidationReport:
    """Outcome of validating an extracted Opportunity against trusted sources."""

    opportunity: Opportunity
    warnings: list[str] = field(default_factory=list)
    needs_human_review: list[str] = field(default_factory=list)


def normalize_quote_text(value: str) -> str:
    """Collapse whitespace for controlled quote-vs-source matching."""
    return re.sub(r"\s+", " ", value.strip())


def quote_matches_source(quote: str, source_text: str) -> bool:
    """Return True if `quote` appears verbatim or whitespace-normalized in `source_text`."""
    q_norm = normalize_quote_text(quote)
    s_norm = normalize_quote_text(source_text)
    if len(q_norm) < 5:
        return False
    return q_norm in s_norm


def _same_url(a: str, b: str) -> bool:
    pa, pb = urlsplit(a.strip()), urlsplit(b.strip())
    return (pa.scheme, pa.netloc, pa.path.rstrip("/"), pa.query) == (
        pb.scheme,
        pb.netloc,
        pb.path.rstrip("/"),
        pb.query,
    )


def validate_rule_semantics(rule: Rule) -> None:
    """Validate rule field, operator, and expected value types."""
    if rule.operator not in SUPPORTED_OPERATORS:
        raise CitationValidationError(f"Unsupported operator: {rule.operator!r}")
    if rule.operator == "review_required":
        return
    if rule.field not in ProfileInput.model_fields:
        raise CitationValidationError(f"Unsupported profile field {rule.field!r}; must use review_required")
    if rule.operator in ("gte", "lte"):
        if isinstance(rule.expected, bool) or not isinstance(rule.expected, (int, float)) or not math.isfinite(rule.expected):
            raise CitationValidationError(f"Numeric operator {rule.operator} requires finite int/float, got {rule.expected!r}")
    if rule.operator == "in":
        if not isinstance(rule.expected, list) or not rule.expected:
            raise CitationValidationError("Operator 'in' requires a non-empty list")
    if rule.operator == "document_present":
        if rule.field != "documents" or not isinstance(rule.expected, str) or not rule.expected.strip():
            raise CitationValidationError("Operator 'document_present' requires field='documents' and string label")


def validate_opportunity_extraction(
    opportunity: Opportunity,
    *,
    trusted_sources: dict[str, TrustedSourceRecord],
    trusted_chunks: dict[str, TrustedChunkRecord],
    allowed_source_ids: set[str] | None = None,
    now: datetime | None = None,
) -> ValidationReport:
    """Validate all evidence citations, rules, dates, and opportunity constraints."""
    current_time = now or datetime.now(timezone.utc)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", opportunity.opportunity_id):
        raise CitationValidationError(f"Invalid opportunity_id: {opportunity.opportunity_id!r}")

    # Check unique IDs
    ev_by_id: dict[str, Evidence] = {}
    for ev in opportunity.evidence:
        if ev.evidence_id in ev_by_id:
            raise CitationValidationError(f"Duplicate evidence_id: {ev.evidence_id}")
        ev_by_id[ev.evidence_id] = ev

    seen_rules: set[str] = set()
    for rule in opportunity.rules:
        if rule.rule_id in seen_rules:
            raise CitationValidationError(f"Duplicate rule_id: {rule.rule_id}")
        seen_rules.add(rule.rule_id)

    # Validate each Evidence record against trusted sources & chunks
    chunks_by_source: dict[str, list[TrustedChunkRecord]] = {}
    for ch in trusted_chunks.values():
        chunks_by_source.setdefault(ch.source_id, []).append(ch)

    for ev in opportunity.evidence:
        src = trusted_sources.get(ev.source_id)
        if src is None:
            raise CitationValidationError(f"Unknown source_id in evidence {ev.evidence_id}: {ev.source_id}")
        if allowed_source_ids is not None and ev.source_id not in allowed_source_ids:
            raise CitationValidationError(
                f"Cross-opportunity evidence contamination: {ev.source_id} not in {sorted(allowed_source_ids)}"
            )
        if not _same_url(str(ev.source_url), src.canonical_url):
            raise CitationValidationError(
                f"Evidence {ev.evidence_id} URL {ev.source_url} does not match authoritative {src.canonical_url}"
            )
        if src.file_type == "html" and ev.page is not None:
            raise CitationValidationError(f"HTML evidence {ev.evidence_id} must have page=None, got {ev.page}")
        if src.file_type == "pdf":
            if ev.page is None or ev.page < 1:
                raise CitationValidationError(f"PDF evidence {ev.evidence_id} requires page >= 1")
            if src.page_count is not None and ev.page > src.page_count:
                raise CitationValidationError(
                    f"Evidence {ev.evidence_id} page {ev.page} exceeds page_count {src.page_count}"
                )
        if ev.retrieved_at.tzinfo is None:
            raise CitationValidationError(f"Evidence {ev.evidence_id} retrieved_at must be timezone-aware")

        # Verify quote appears in trusted chunks for this source (and matching page for PDFs)
        candidate_chunks = chunks_by_source.get(ev.source_id, [])
        if src.file_type == "pdf":
            page_chunks = [c for c in candidate_chunks if c.page == ev.page]
            if not page_chunks:
                raise CitationValidationError(
                    f"No trusted chunks found for {ev.source_id} page {ev.page}"
                )
            matched = any(quote_matches_source(ev.quote, c.text) for c in page_chunks)
        else:
            matched = any(quote_matches_source(ev.quote, c.text) for c in candidate_chunks)

        if not matched:
            raise CitationValidationError(
                f"Fabricated or altered quote in {ev.evidence_id} (source={ev.source_id}, page={ev.page})"
            )

    # Validate rules and semantic substantiation checks
    needs_review: list[str] = []
    warnings: list[str] = []
    hardened_rules: list[Rule] = []
    for rule in opportunity.rules:
        if not rule.evidence_ids:
            raise CitationValidationError(f"Rule {rule.rule_id} has no evidence_ids")
        for eid in rule.evidence_ids:
            if eid not in ev_by_id:
                raise CitationValidationError(f"Rule {rule.rule_id} references missing evidence_id {eid}")
        validate_rule_semantics(rule)

        # Downgrade conditional/optional mandatory rules to review_required so
        # Member 4 does not falsely mark an applicant ineligible.
        if rule.mandatory and rule.operator != "review_required":
            combined_quotes = " ".join(ev_by_id[eid].quote.lower() for eid in rule.evidence_ids)
            if any(marker in combined_quotes for marker in SOFT_MANDATORY_MARKERS):
                msg = (
                    f"Rule {rule.rule_id} marked mandatory=True but cited quote contains "
                    "conditional/optional wording; converted to review_required."
                )
                needs_review.append(msg)
                warnings.append(msg)
                rule = rule.model_copy(
                    update={
                        "operator": "review_required",
                        "expected": f"Conditional/optional requirement ({rule.field}={rule.expected!r}); manual review required.",
                    }
                )
        hardened_rules.append(rule)

    # Validate deadline_at timezone and availability state
    validated_opp = opportunity.model_copy(update={"rules": hardened_rules})
    if validated_opp.deadline_at is not None:
        if validated_opp.deadline_at.tzinfo is None:
            raise CitationValidationError("deadline_at must be timezone-aware")
        if validated_opp.deadline_at <= current_time and validated_opp.state != "closed":
            validated_opp = validated_opp.model_copy(update={"state": "closed"})
            warnings.append("Opportunity deadline has passed; state normalized to 'closed'.")

    if validated_opp.state == "unknown":
        warnings.append("Opportunity availability is unknown; verify with issuing authority.")

    # Re-run full Pydantic validation
    validated_opp = Opportunity.model_validate(validated_opp.model_dump())
    return ValidationReport(opportunity=validated_opp, warnings=warnings, needs_human_review=needs_review)
