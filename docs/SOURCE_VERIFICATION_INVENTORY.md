# Module 3 — Official Source Verification Inventory

All newly collected sources remain `unverified` in `data/manifests/sources_manifest.csv` until manually signed off. Existing Module 5 (`rs_001`–`rs_008`) and Module 3 seed (`ln_001`–`ln_002`) rows are preserved.

---

## Summary Counts
- **Financing sources (`ln_001`–`ln_008`)**: **8** total (**7** readable PDFs + **1** HTML product page)
- **Tender sources (`tn_001`–`tn_008`)**: **8** total (**5** readable PDFs, **1** full scanned PDF `tn_001`, **1** HTML index portal `tn_005`; note `tn_003` and `tn_006` are IFB + Bidding Document for the **same** SLTDA tender)
- **Distinct readable & searchable loan/tender opportunities**: **11** (`ln_001`–`ln_008` = 8 loans; `tn_002`, `tn_003`/`tn_006`, `tn_004`, `tn_007`, `tn_008` = 5 distinct tenders; **13** distinct readable opportunities total, exceeding the 10-document target without relying on OCR).

---

## Financing Sources (`loan`)

| Source ID | Publisher | Title | Format | Readable Pages / Chunks | Provenance & Quality Notes | Verification Status |
|---|---|---|---|---|---|---|
| `ln_001` | People's Bank | SMED scheme | PDF | 2 pages / 5 chunks | Original `/roastoth/` URL returned 404; current `wp-content/uploads/2025/02/SMED-English.pdf` matched exact SHA-256 (`5f206738...`). | `unverified` (ready for review) |
| `ln_002` | People's Bank | People's Power loan scheme | PDF | 2 pages / 6 chunks | Original `/roastoth/` URL returned 404; current `wp-content/uploads/2025/07/KFD_Peoples-Power-Loan-Scheme-English.pdf` matched exact SHA-256 (`2d7a91d6...`). | `unverified` (ready for review) |
| `ln_003` | People's Bank | Business Power SME loan facilities | PDF | 2 pages / 4 chunks | Clean text extraction; covers priority sectors, turnover Rs. 20 Mn–1 Bn, up to Rs. 250 Mn. | `unverified` (ready for review) |
| `ln_004` | People's Bank | People's SPARK loan scheme | PDF | 2 pages / 5 chunks | Clean text extraction; youth/entrepreneur loan up to Rs. 2.5 Mn. | `unverified` (ready for review) |
| `ln_005` | People's Bank | Green Power loan scheme | PDF | 2 pages / 5 chunks | Clean text extraction; green finance SME facilities. | `unverified` (ready for review) |
| `ln_006` | Bank of Ceylon | Special Loan Scheme for Sustainable Energy and Eco-Friendly Products | HTML | 4 sections (`page=None`) | Official BOC product page; top nav wrapper still leaves minor header link text in first section. | `unverified` (needs HTML review) |
| `ln_007` | People's Bank | Solar Power Loan Scheme (Key Fact Document) | PDF | 2 pages / 4 chunks | Clean text extraction; solar energy loan scheme. | `unverified` (ready for review) |
| `ln_008` | People's Bank | Vanitha Saviya Loan Scheme (Women Entrepreneurs) | PDF | 2 pages / 6 chunks | Clean text extraction; women entrepreneurs up to Rs. 25 Mn. | `unverified` (ready for review) |

---

## Tender & Procurement Sources (`tender`)

| Source ID | Publisher | Title | Format | Readable Pages / Chunks | Provenance & Quality Notes | Verification Status |
|---|---|---|---|---|---|---|
| `tn_001` | Ministry of Health | Procurement of Computers and Peripherals for NMRA Digitalization | PDF | 48 pages (48 scanned) / 0 chunks | **OCR required** — all 48 pages are image-only scans. Excluded from rule extraction until OCR is applied. | `unverified` (`OCR_REQUIRED`) |
| `tn_002` | Ministry of Health | Tender Document for PHNO | PDF | 77 pages / 182 chunks | Clean text extraction (RFP for Family Counselling Training for PHNOs). | `unverified` (ready for review) |
| `tn_003` | SLTDA | SLTDA Tender Advertisement (2026-12-11) | PDF | 2 pages / 4 chunks | **Same opportunity as `tn_006`** (`SLTDA/R&IR/S/NS/Tourism Awards Consultant/2026/46`, IFB). | `unverified` (group with `tn_006`) |
| `tn_004` | SLTDA | Hiring Service Provider for Inbound/Outbound Tourist Surveys | PDF | 2 pages / 6 chunks | Clean text extraction (IFB). | `unverified` (ready for review) |
| `tn_005` | Bank of Ceylon | Bank of Ceylon Tender Notices Portal | HTML | 4 sections (`page=None`) | **Discovery/index portal only** — lists links to tender PDFs rather than a single tender's terms. | `unverified` (`INDEX_ONLY`) |
| `tn_006` | SLTDA | SLTDA Bidding Document (2026-12-11) | PDF | 26 pages (9 scanned, 17 text) / 33 chunks | **Same opportunity as `tn_003`** (`SLTDA/R&IR/S/NS/Tourism Awards Consultant/2026/46`, full RFP). 9 scanned annex pages flagged for OCR. | `unverified` (group with `tn_003`) |
| `tn_007` | SLTDA | NHR Janitorial Services Tender Advertisement | PDF | 2 pages / 6 chunks | Clean text extraction (IFB for National Holiday Resorts). | `unverified` (ready for review) |
| `tn_008` | SLTDA | Yala Access Road NCB Bidding Document | PDF | 67 pages (14 scanned, 53 text) / 142 chunks | Text-bearing NCB sections extracted cleanly; 14 scanned drawing/annex pages flagged for OCR. | `unverified` (ready for review) |
