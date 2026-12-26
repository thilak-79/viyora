"""Tests for evidence and citation validation invariants."""

from datetime import datetime, timedelta, timezone

import pytest

from app.rag.validators import (
    CitationValidationError,
    TrustedChunkRecord,
    TrustedSourceRecord,
    validate_opportunity_extraction,
    validate_rule_semantics,
)
from app.schemas.models import Evidence, Opportunity, Rule


def _fixtures():
    now = datetime(2026, 12, 26, tzinfo=timezone.utc)
    sources = {
        "ln_003": TrustedSourceRecord(
            source_id="ln_003",
            canonical_url="https://www.peoplesbank.lk/wp-content/uploads/2025/02/Business-Power-English.pdf",
            file_type="pdf",
            retrieved_at=now,
            status="verified",
            page_count=2,
        ),
        "ln_006": TrustedSourceRecord(
            source_id="ln_006",
            canonical_url="https://www.boc.lk/green-loans",
            file_type="html",
            retrieved_at=now,
            status="verified",
            page_count=None,
        ),
    }
    chunks = {
        "c1": TrustedChunkRecord(
            chunk_id="c1",
            source_id="ln_003",
            page=1,
            section="Eligibility",
            text="Business Power loans require valid Business Registration and 2 years operating experience.",
        ),
        "c2": TrustedChunkRecord(
            chunk_id="c2",
            source_id="ln_006",
            page=None,
            section="Overview",
            text="Applicants may submit environmental clearance if applicable.",
        ),
    }
    return now, sources, chunks


def _valid_opp(now: datetime) -> Opportunity:
    return Opportunity(
        opportunity_id="opp_ln_003",
        type="loan",
        title="Business Power SME Loan",
        provider="People's Bank",
        state="unknown",
        deadline_at=None,
        is_demo=False,
        rules=[
            Rule(
                rule_id="r1",
                field="documents",
                operator="document_present",
                expected="business_registration",
                mandatory=True,
                evidence_ids=["ev1"],
            )
        ],
        evidence=[
            Evidence(
                evidence_id="ev1",
                source_id="ln_003",
                source_url="https://www.peoplesbank.lk/wp-content/uploads/2025/02/Business-Power-English.pdf",
                page=1,
                quote="Business Power loans require valid Business Registration",
                retrieved_at=now,
                section="Eligibility",
            )
        ],
    )


def test_valid_citation_passes_and_expired_deadline_normalizes_closed():
    now, sources, chunks = _fixtures()
    opp = _valid_opp(now).model_copy(
        update={
            "state": "active",
            "deadline_at": now - timedelta(days=1),
        }
    )
    report = validate_opportunity_extraction(
        opp,
        trusted_sources=sources,
        trusted_chunks=chunks,
        allowed_source_ids={"ln_003"},
        now=now,
    )
    assert report.opportunity.state == "closed"
    assert any("closed" in w for w in report.warnings)


def test_fabricated_quote_rejected():
    now, sources, chunks = _fixtures()
    opp = _valid_opp(now)
    opp.evidence[0] = opp.evidence[0].model_copy(
        update={"quote": "This completely fabricated requirement is not in the PDF."}
    )
    with pytest.raises(CitationValidationError, match="Fabricated or altered quote"):
        validate_opportunity_extraction(opp, trusted_sources=sources, trusted_chunks=chunks, now=now)


def test_fabricated_url_and_bad_page_rejected():
    now, sources, chunks = _fixtures()
    opp_bad_url = _valid_opp(now)
    opp_bad_url.evidence[0] = opp_bad_url.evidence[0].model_copy(
        update={"source_url": "https://evil.example.com/fake.pdf"}
    )
    with pytest.raises(CitationValidationError, match="does not match authoritative"):
        validate_opportunity_extraction(opp_bad_url, trusted_sources=sources, trusted_chunks=chunks, now=now)

    opp_bad_page = _valid_opp(now)
    opp_bad_page.evidence[0] = opp_bad_page.evidence[0].model_copy(update={"page": 99})
    with pytest.raises(CitationValidationError, match="exceeds page_count"):
        validate_opportunity_extraction(opp_bad_page, trusted_sources=sources, trusted_chunks=chunks, now=now)


def test_cross_opportunity_contamination_rejected():
    now, sources, chunks = _fixtures()
    opp = _valid_opp(now)
    with pytest.raises(CitationValidationError, match="Cross-opportunity evidence contamination"):
        validate_opportunity_extraction(
            opp,
            trusted_sources=sources,
            trusted_chunks=chunks,
            allowed_source_ids={"ln_006"},
            now=now,
        )


def test_html_page_must_be_none_and_soft_mandatory_flagged():
    now, sources, chunks = _fixtures()
    opp_html_with_page = Opportunity(
        opportunity_id="opp_ln_006",
        type="loan",
        title="BOC Green Loan",
        provider="Bank of Ceylon",
        state="unknown",
        rules=[
            Rule(
                rule_id="r1",
                field="environmental_clearance",
                operator="review_required",
                expected="if applicable",
                mandatory=True,
                evidence_ids=["ev1"],
            )
        ],
        evidence=[
            Evidence(
                evidence_id="ev1",
                source_id="ln_006",
                source_url="https://www.boc.lk/green-loans",
                page=1,
                quote="Applicants may submit environmental clearance if applicable.",
                retrieved_at=now,
            )
        ],
    )
    with pytest.raises(CitationValidationError, match="HTML evidence ev1 must have page=None"):
        validate_opportunity_extraction(opp_html_with_page, trusted_sources=sources, trusted_chunks=chunks, now=now)

    opp_html_with_page.evidence[0] = opp_html_with_page.evidence[0].model_copy(update={"page": None})
    # Also verify an unconditional mandatory rule with conditional wording is safely downgraded
    opp_conditional = opp_html_with_page.model_copy(
        update={
            "rules": [
                Rule(
                    rule_id="r1",
                    field="registered",
                    operator="eq",
                    expected=True,
                    mandatory=True,
                    evidence_ids=["ev1"],
                )
            ]
        }
    )
    report = validate_opportunity_extraction(opp_conditional, trusted_sources=sources, trusted_chunks=chunks, now=now)
    assert report.opportunity.rules[0].operator == "review_required"
    assert any("converted to review_required" in item for item in report.needs_human_review)


def test_rule_semantics_validation():
    bad_bool_rule = Rule.model_construct(
        rule_id="r1",
        field="years_operating",
        operator="gte",
        expected=True,
        mandatory=True,
        evidence_ids=["ev1"],
    )
    with pytest.raises(CitationValidationError, match="finite int/float"):
        validate_rule_semantics(bad_bool_rule)
