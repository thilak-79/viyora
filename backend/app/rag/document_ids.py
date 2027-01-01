"""Canonical document identifiers and alias normalization for Module 3.

Module 4 (`app.eligibility.operators`) performs exact, case-sensitive
membership checks (`expected in actual`) for `document_present` rules.
This module normalizes extracted document labels into canonical snake_case
identifiers while keeping confirmed identifiers distinct from proposed ones.
"""

import re
from typing import Final

# Confirmed across Modules 2, 3, and 4 (frontend/src/types/profile.ts & backend).
CONFIRMED_DOCUMENT_IDS: Final[frozenset[str]] = frozenset({
    "business_registration",
    "business_plan",
    "supplier_registration",
})

# Proposed identifiers pending confirmation from Members 2 and 4.
PROPOSED_DOCUMENT_IDS: Final[frozenset[str]] = frozenset({
    "national_identity_card",
    "tax_registration_certificate",
    "tax_clearance_certificate",
    "bank_statements",
    "audited_financial_statements",
    "financial_statements",
    "cash_flow_projection",
    "proof_of_address",
    "trade_license",
    "quotation",
    "collateral_documents",
    "bid_security",
    "experience_certificates",
    "technical_proposal",
    "financial_proposal",
})

CANONICAL_DOCUMENT_IDS: Final[frozenset[str]] = (
    CONFIRMED_DOCUMENT_IDS | PROPOSED_DOCUMENT_IDS
)

# Maps normalized lowercase labels to canonical snake_case identifiers.
# Distinct legal/practical documents (e.g. tax_registration_certificate vs
# tax_clearance_certificate, or pitch_deck vs business_plan) are never merged.
DOCUMENT_ALIASES: Final[dict[str, str]] = {
    # Confirmed: business_registration
    "business_registration": "business_registration",
    "business registration": "business_registration",
    "business registration (br)": "business_registration",
    "business registration certificate": "business_registration",
    "certificate of business registration": "business_registration",
    "br certificate": "business_registration",
    "br": "business_registration",
    "certificate of incorporation": "business_registration",
    # Confirmed: business_plan
    "business_plan": "business_plan",
    "business plan": "business_plan",
    "sme business plan": "business_plan",
    "detailed business plan": "business_plan",
    # Confirmed: supplier_registration
    "supplier_registration": "supplier_registration",
    "supplier registration": "supplier_registration",
    "supplier registration certificate": "supplier_registration",
    "vendor registration": "supplier_registration",
    # Proposed: national_identity_card
    "national_identity_card": "national_identity_card",
    "national identity card": "national_identity_card",
    "nic": "national_identity_card",
    "nic / director identification": "national_identity_card",
    "director nic": "national_identity_card",
    "national id": "national_identity_card",
    # Proposed: tax_registration_certificate
    "tax_registration_certificate": "tax_registration_certificate",
    "tax registration certificate": "tax_registration_certificate",
    "tax identification number (tin)": "tax_registration_certificate",
    "tax identification number": "tax_registration_certificate",
    "tin certificate": "tax_registration_certificate",
    "tin": "tax_registration_certificate",
    # Proposed: tax_clearance_certificate
    "tax_clearance_certificate": "tax_clearance_certificate",
    "tax clearance certificate": "tax_clearance_certificate",
    "tax clearance": "tax_clearance_certificate",
    # Proposed: bank_statements
    "bank_statements": "bank_statements",
    "bank statements": "bank_statements",
    "bank statement": "bank_statements",
    "bank statements (6 months)": "bank_statements",
    "6 months bank statements": "bank_statements",
    "certified bank statements": "bank_statements",
    # Proposed: audited_financial_statements
    "audited_financial_statements": "audited_financial_statements",
    "audited financial statements": "audited_financial_statements",
    "audited accounts": "audited_financial_statements",
    # Proposed: financial_statements
    "financial_statements": "financial_statements",
    "financial statements": "financial_statements",
    "unaudited financial statements": "financial_statements",
    "management accounts": "financial_statements",
    # Proposed: cash_flow_projection
    "cash_flow_projection": "cash_flow_projection",
    "cash flow projection": "cash_flow_projection",
    "cash flow forecast": "cash_flow_projection",
    "projected cash flow": "cash_flow_projection",
    # Proposed: proof_of_address
    "proof_of_address": "proof_of_address",
    "proof of address": "proof_of_address",
    "address proof": "proof_of_address",
    "utility bill": "proof_of_address",
    # Proposed: trade_license
    "trade_license": "trade_license",
    "trade license": "trade_license",
    "trade licence": "trade_license",
    "municipal trade license": "trade_license",
    # Proposed: quotation
    "quotation": "quotation",
    "supplier quotation": "quotation",
    "proforma invoice": "quotation",
    "price quotation": "quotation",
    # Proposed: collateral_documents
    "collateral_documents": "collateral_documents",
    "collateral documents": "collateral_documents",
    "security documents": "collateral_documents",
    "title deed": "collateral_documents",
    # Proposed: bid_security
    "bid_security": "bid_security",
    "bid security": "bid_security",
    "bid bond": "bid_security",
    "tender security": "bid_security",
    # Proposed: experience_certificates
    "experience_certificates": "experience_certificates",
    "experience certificates": "experience_certificates",
    "past performance certificates": "experience_certificates",
    "client reference letters": "experience_certificates",
    # Proposed: technical_proposal
    "technical_proposal": "technical_proposal",
    "technical proposal": "technical_proposal",
    "technical bid": "technical_proposal",
    # Proposed: financial_proposal
    "financial_proposal": "financial_proposal",
    "financial proposal": "financial_proposal",
    "commercial proposal": "financial_proposal",
    "price schedule": "financial_proposal",
}


def _normalize_key(label: str) -> str:
    """Collapse internal whitespace and lowercase for alias lookup."""
    return re.sub(r"\s+", " ", label.strip().lower())


def canonicalize_document_id(label: str) -> str | None:
    """Return the canonical snake_case identifier for a document label, or None."""
    if not isinstance(label, str):
        return None
    stripped = label.strip()
    if not stripped:
        return None
    if stripped in CANONICAL_DOCUMENT_IDS:
        return stripped
    key = _normalize_key(stripped)
    if key in DOCUMENT_ALIASES:
        return DOCUMENT_ALIASES[key]
    snake = re.sub(r"[\s\-]+", "_", key)
    return DOCUMENT_ALIASES.get(snake)


def is_confirmed_document_id(doc_id: str) -> bool:
    """Return True only if doc_id is confirmed across Modules 2, 3, and 4."""
    return doc_id in CONFIRMED_DOCUMENT_IDS


def is_canonical_document_id(doc_id: str) -> bool:
    """Return True if doc_id is either a confirmed or proposed canonical ID."""
    return doc_id in CANONICAL_DOCUMENT_IDS


def is_valid_snake_case_id(doc_id: str) -> bool:
    """Check Module 4 label constraints and snake_case formatting."""
    return (
        isinstance(doc_id, str)
        and 1 <= len(doc_id) <= 200
        and doc_id == doc_id.strip()
        and bool(re.fullmatch(r"[a-z][a-z0-9_]*", doc_id))
    )
