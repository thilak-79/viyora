# Module 3 — Official Source Verification Inventory

Manually verified by `nithilaa0305` on `2026-12-26`. Existing Module 5 (`rs_001`–`rs_008`) rows remain untouched.

---

## Summary Counts
- **Verified source documents**: **15** (`ln_001`–`ln_008`, `tn_002`, `tn_003`, `tn_004`, `tn_006`, `tn_007`, `tn_008`, `tn_010`)
- **Distinct verified opportunities**: **13** (**8** loans + **5** tenders):
  - **Active (`2`)**: `opp_tn_sltda_tourism_awards_2027` (`tn_003` + `tn_006`, deadline `2026-12-30T14:00:00+05:30`), `opp_tn_sltda_tourist_surveys` (`tn_004`, deadline `2026-12-30T14:00:00+05:30`, IFB only)
  - **Closed (`3`)**: `opp_tn_moh_phno_rfp` (`tn_002`, `2025-12-09`), `opp_tn_sltda_nhr_janitorial` (`tn_007` + `tn_010`, `2026-09-15`), `opp_tn_sltda_yala_access_road` (`tn_008`, `2025-12-23`)
  - **Unknown (`8`)**: `ln_001`–`ln_008` (ongoing bank loan products with no stated closing date)
- **Excluded `unverified` sources (`3`)**:
  - `tn_001` (`OCR_REQUIRED` — 48/48 scanned pages)
  - `tn_005` (`INDEX_ONLY` — Bank of Ceylon tender notices portal table)
  - `tn_009` (`OCR_REQUIRED` — April 2026 Ministry of Health `PDF693-compressed.pdf`, 77/77 scanned pages, cross-referenced to `tn_002`)

---

## Verified Financing Sources (`loan`)

| Source ID | Opportunity ID | Publisher | Format | Availability | Verification Status |
|---|---|---|---|---|---|
| `ln_001` | `opp_ln_peoples_smed` | People's Bank | PDF (2p, 5c) | `unknown` (`deadline_at=None`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `ln_002` | `opp_ln_peoples_power` | People's Bank | PDF (2p, 6c) | `unknown` (`deadline_at=None`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `ln_003` | `opp_ln_peoples_business_power` | People's Bank | PDF (2p, 4c) | `unknown` (`deadline_at=None`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `ln_004` | `opp_ln_peoples_spark` | People's Bank | PDF (2p, 5c) | `unknown` (`deadline_at=None`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `ln_005` | `opp_ln_peoples_green_power` | People's Bank | PDF (2p, 5c) | `unknown` (`deadline_at=None`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `ln_006` | `opp_ln_boc_sustainable_energy` | Bank of Ceylon | HTML (7s, 7c) | `unknown` (`deadline_at=None`, `page=None`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `ln_007` | `opp_ln_peoples_solar_power` | People's Bank | PDF (2p, 4c) | `unknown` (`deadline_at=None`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `ln_008` | `opp_ln_peoples_vanitha_saviya` | People's Bank | PDF (2p, 6c) | `unknown` (`deadline_at=None`) | `verified` (`nithilaa0305`, `2026-12-26`) |

---

## Verified & Excluded Tender Sources (`tender`)

| Source ID | Opportunity ID | Publisher | Format / Pages | Availability | Status |
|---|---|---|---|---|---|
| `tn_002` | `opp_tn_moh_phno_rfp` | Ministry of Health | PDF (77p, 182c) | `closed` (`2025-12-09T10:00:00+05:30`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `tn_003` | `opp_tn_sltda_tourism_awards_2027` | SLTDA | PDF (2p, 4c) | `active` (`2026-12-30T14:00:00+05:30`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `tn_006` | `opp_tn_sltda_tourism_awards_2027` | SLTDA | PDF (26p: 17c, 2 div, 7 blank; 33 chunks) | `active` (`2026-12-30T14:00:00+05:30`; p.18 typo `2026-12-02` noted) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `tn_004` | `opp_tn_sltda_tourist_surveys` | SLTDA | PDF (2p, 6c; `ifb_only_paid_bidding_doc`) | `active` (`2026-12-30T14:00:00+05:30`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `tn_007` | `opp_tn_sltda_nhr_janitorial` | SLTDA | PDF (2p, 6c) | `closed` (`2026-09-15T14:00:00+05:30`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `tn_010` | `opp_tn_sltda_nhr_janitorial` | SLTDA | PDF (47p, 117c) | `closed` (`2026-09-15T14:00:00+05:30`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `tn_008` | `opp_tn_sltda_yala_access_road` | SLTDA | PDF (67p: 65 text + p.66 map + p.67 CAD drawings) | `closed` (`2025-12-23T14:00:00+05:30`) | `verified` (`nithilaa0305`, `2026-12-26`) |
| `tn_001` | — | Ministry of Health | PDF (48/48 scanned) | — | `unverified` (`OCR_REQUIRED`, excluded) |
| `tn_005` | — | Bank of Ceylon | HTML index table | — | `unverified` (`INDEX_ONLY`, excluded) |
| `tn_009` | — | Ministry of Health | PDF (77/77 scanned, `2026-04-23`) | — | `unverified` (`OCR_REQUIRED`, excluded) |
