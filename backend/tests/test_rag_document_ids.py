"""Tests for canonical document identifier normalization and Module 4 compatibility."""

from uuid import uuid4

import pytest

from app.eligibility.operators import evaluate_rule, valid_document_label
from app.rag.document_ids import (
    CANONICAL_DOCUMENT_IDS,
    CONFIRMED_DOCUMENT_IDS,
    PROPOSED_DOCUMENT_IDS,
    canonicalize_document_id,
    is_canonical_document_id,
    is_confirmed_document_id,
    is_valid_snake_case_id,
)
from app.schemas.models import BusinessProfile, Rule


def test_confirmed_and_proposed_sets_are_disjoint():
    assert CONFIRMED_DOCUMENT_IDS == {
        "business_registration",
        "business_plan",
        "supplier_registration",
    }
    assert CONFIRMED_DOCUMENT_IDS.isdisjoint(PROPOSED_DOCUMENT_IDS)
    assert len(PROPOSED_DOCUMENT_IDS) == 15
    assert CANONICAL_DOCUMENT_IDS == CONFIRMED_DOCUMENT_IDS | PROPOSED_DOCUMENT_IDS


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Certificate of Business Registration", "business_registration"),
        ("Business Registration Certificate", "business_registration"),
        ("Business Registration (BR)", "business_registration"),
        ("  business   registration ", "business_registration"),
        ("Business Plan", "business_plan"),
        ("SME Business Plan", "business_plan"),
        ("Supplier Registration", "supplier_registration"),
        ("NIC / Director Identification", "national_identity_card"),
        ("Tax Identification Number (TIN)", "tax_registration_certificate"),
        ("Tax Clearance Certificate", "tax_clearance_certificate"),
        ("Bank Statements (6 Months)", "bank_statements"),
        ("Audited Financial Statements", "audited_financial_statements"),
        ("Financial Statements", "financial_statements"),
        ("Cash Flow Projection", "cash_flow_projection"),
        ("Proof of Address", "proof_of_address"),
        ("Trade License", "trade_license"),
        ("Proforma Invoice", "quotation"),
        ("Collateral Documents", "collateral_documents"),
        ("Bid Bond", "bid_security"),
        ("Experience Certificates", "experience_certificates"),
        ("Technical Proposal", "technical_proposal"),
        ("Financial Proposal", "financial_proposal"),
    ],
)
def test_canonicalize_document_id(raw, expected):
    assert canonicalize_document_id(raw) == expected


def test_distinct_documents_are_not_merged():
    assert canonicalize_document_id("Pitch Deck") is None
    assert canonicalize_document_id("Tax Clearance Certificate") != canonicalize_document_id(
        "Tax Identification Number (TIN)"
    )
    assert canonicalize_document_id("Audited Financial Statements") != canonicalize_document_id(
        "Financial Statements"
    )
    assert canonicalize_document_id("Unknown Random Document") is None
    assert canonicalize_document_id("   ") is None


def test_confirmed_vs_proposed_helpers():
    for doc_id in CONFIRMED_DOCUMENT_IDS:
        assert is_confirmed_document_id(doc_id)
        assert is_canonical_document_id(doc_id)
    for doc_id in PROPOSED_DOCUMENT_IDS:
        assert not is_confirmed_document_id(doc_id)
        assert is_canonical_document_id(doc_id)


def test_all_canonical_ids_compatible_with_module4():
    for doc_id in CANONICAL_DOCUMENT_IDS:
        assert is_valid_snake_case_id(doc_id)
        assert valid_document_label(doc_id)


def test_module4_evaluate_rule_with_normalized_document():
    normalized = canonicalize_document_id("Certificate of Business Registration")
    assert normalized == "business_registration"

    profile = BusinessProfile(
        profile_id=uuid4(),
        sector="Bakery",
        idea="Artisan bakery",
        business_stage="operating",
        documents=[normalized],
    )
    rule = Rule(
        rule_id="rule_001",
        field="documents",
        operator="document_present",
        expected="business_registration",
        mandatory=True,
        evidence_ids=["ev_001"],
    )
    check = evaluate_rule(profile, rule)
    assert check.status == "pass"
