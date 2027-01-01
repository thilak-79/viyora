# Canonical Document Identifier Mapping (Module 3)

This document defines the canonical `snake_case` document identifiers used in `document_present` eligibility rules (`field: "documents"`).

Module 4 (`backend/app/eligibility/operators.py`) performs **exact, case-sensitive** membership matching (`expected in profile.documents`), and Module 2 (`frontend/src/types/profile.ts`) maps user-selected display labels to API identifiers.

---

## 1. Confirmed Identifiers (Active Across Modules 2, 3, and 4)

| Canonical ID | Frontend Display Label (`profile.ts`) | Recognized Aliases |
|---|---|---|
| `business_registration` | `Business Registration (BR)` | `Certificate of Business Registration`, `Business Registration Certificate`, `BR Certificate`, `BR`, `Certificate of Incorporation` |
| `business_plan` | `Business Plan` | `SME Business Plan`, `Detailed Business Plan` *(Note: `Pitch Deck` is intentionally NOT mapped here)* |
| `supplier_registration` | `Supplier Registration` | `Supplier Registration Certificate`, `Vendor Registration` |

---

## 2. Proposed Identifiers (Pending Review by Members 2 and 4)

| Canonical ID | Suggested Frontend Label | Recognized Aliases |
|---|---|---|
| `national_identity_card` | `NIC / Director Identification` | `National Identity Card`, `NIC`, `Director NIC`, `National ID` |
| `tax_registration_certificate` | `Tax Identification Number (TIN)` | `Tax Registration Certificate`, `Tax Identification Number`, `TIN Certificate`, `TIN` |
| `tax_clearance_certificate` | `Tax Clearance Certificate` | `Tax Clearance` *(Kept distinct from `tax_registration_certificate`)* |
| `bank_statements` | `Bank Statements (6 Months)` | `Bank Statement`, `6 Months Bank Statements`, `Certified Bank Statements` |
| `audited_financial_statements` | `Audited Financial Statements` | `Audited Accounts` *(Kept distinct from unaudited `financial_statements`)* |
| `financial_statements` | `Financial Statements` | `Unaudited Financial Statements`, `Management Accounts` |
| `cash_flow_projection` | `Cash Flow Projection` | `Cash Flow Forecast`, `Projected Cash Flow` |
| `proof_of_address` | `Proof of Address` | `Address Proof`, `Utility Bill` |
| `trade_license` | `Trade License` | `Trade Licence`, `Municipal Trade License` |
| `quotation` | `Supplier Quotation` | `Quotation`, `Proforma Invoice`, `Price Quotation` |
| `collateral_documents` | `Collateral Documents` | `Security Documents`, `Title Deed` |
| `bid_security` | `Bid Security` | `Bid Bond`, `Tender Security` |
| `experience_certificates` | `Experience Certificates` | `Past Performance Certificates`, `Client Reference Letters` |
| `technical_proposal` | `Technical Proposal` | `Technical Bid` |
| `financial_proposal` | `Financial Proposal` | `Commercial Proposal`, `Price Schedule` |

---

## 3. Contract Example

```json
{
  "rule_id": "rule_001",
  "field": "documents",
  "operator": "document_present",
  "expected": "business_registration",
  "mandatory": true,
  "evidence_ids": ["evidence_001"]
}
```
