# Gold case review sheet (DRAFT, not reviewed)

96 synthetic profiles against two People's Bank loan schemes. Nothing is scored until a reviewer is filled in.

## Sources (page wording as retrieved 2026-12-24, via an automated page reader: check each quote)

| Rule | Clause | Source |
|---|---|---|
| SMED-turnover | "annual turnover more than Rs. 20.0Mn and not exceeding Rs. 1.0Bn" | https://www.peoplesbank.lk/roastoth/2025/02/SMED-English.pdf |
| SMED-registration | "Should have a Business Registration" | same |
| PPL-turnover | "annual turnover up to Rs. 25.0 Mn" | https://www.peoplesbank.lk/roastoth/2025/07/KFD_Peoples-Power-Loan-Scheme-English.pdf |
| PPL-amount | "Facility Amount Rs. 5.0 Mn." (read as a cap: assumption) | same |
| PPL-registration | "must submit the Business Registration for loans exceeding Rs.1.0Mn" | same |

Whether either scheme is still open is not confirmed.

## Labelling choices to agree BEFORE any run
1. Any failed rule gives potentially_ineligible. Otherwise any unknown rule gives insufficient_information. Otherwise potentially_eligible.
2. Conditions the profile cannot hold (age, defaulter, current account, viability, sector priority, own contribution) are listed as manual review and do NOT change the label.
3. Annual turnover = 12 x monthly_revenue_lkr. This is our assumption.
4. People's Power "Rs. 5.0 Mn." appears under "Facility Amount" without the word "Maximum". Treating it as a cap is our assumption.

If the reviewer rejects a choice, relabel before running anything.

## Reviewer steps
1. Open both PDFs and check the five quotes.
2. Check each row's label against the quotes, without looking at the eligibility code.
3. Put your name in the reviewer column only for rows you checked. Correct wrong labels and note why.

The reviewer must not be the person who built the eligibility module. The holdout rows are not used for tuning.

## Limits
- Only two schemes, both loans, no tenders. Cases are boundary combinations, not real applicants.
- The backend must hold opportunities with IDs opp_ln_peoples_smed and opp_ln_peoples_power before predictions can be exported.

## Recording decisions
Fill `agree (y/n)` in docs/REVIEWER_VIEW.csv (if n, give `correct_status`), then run `python tools/apply_review.py "Your Name"`.
