import re
from html import escape
from app.schemas.models import AssessmentResponse, BusinessProfile
from app.schemas.advanced_finance import AdvancedFinanceResponse
from app.eligibility.ranking import rank

REPORT_CSS = """
@page { size: A4 portrait; margin: 14mm; }
* { box-sizing: border-box; }
body { margin: 24px auto; max-width: 850px; padding: 0 16px;
       font: 14px/1.5 Arial, sans-serif; color: #172b22; background: white; }
h1 { margin: 0; color: #07583d; font-size: 24px; }
h2 { margin: 24px 0 8px; font-size: 18px; color: #07583d; }
h3 { margin: 16px 0 6px; font-size: 15px; }
h1, h2, h3 { break-after: avoid; }
p, li, td, th { overflow-wrap: anywhere; }
table { width: 100%; border-collapse: collapse; }
th, td { border: 1px solid #b8c7bf; padding: 7px; text-align: left; vertical-align: top; }
tr { break-inside: avoid; }
thead { display: table-header-group; }
.warning { border: 1px solid #b18721; padding: 10px; margin: 10px 0; }
.evidence { border-left: 3px solid #b8c7bf; padding-left: 10px; break-inside: avoid; }
a { color: #07583d; }
@media print {
  body { max-width: none; margin: 0; padding: 0; font-size: 11pt; }
  .warning, .evidence { color: #111; }
}
"""

# Not allowed in XML, so they would make the PDF export fail. They occur in PDF text and pasted input.
CONTROL_CHARACTERS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

def safe(value):
    text = "Unavailable" if value is None else str(value)
    return escape(CONTROL_CHARACTERS.sub(" ", text), quote=True)

def location(evidence):
    """Web pages have no page number, so their section is the only location."""
    parts = [f"Page {evidence.page}"] if evidence.page else []
    parts += [f"Section {evidence.section}"] if evidence.section else []
    return safe(" | ".join(parts) or "Page unavailable")

def table(rows):
    return "<table><tbody>" + "".join(
        f"<tr><th>{safe(label)}</th><td>{safe(value)}</td></tr>"
        for label, value in rows
    ) + "</tbody></table>"

def source(url):
    if url is None:
        return "Unavailable"
    return f'<a href="{safe(url)}" rel="noreferrer noopener">{safe(url)}</a>'

def ranking_blocks(result: AssessmentResponse) -> list[str]:
    blocks = ["<h3>Opportunity ranking at assessment time</h3>"]
    if result.state not in ("completed", "partial"):
        return blocks + ["<p>Ranking unavailable for this assessment state.</p>"]
    blocks.append(
        f"<p>Neutral overall ranking (no preferred opportunity type), as of "
        f"{safe(result.updated_at.isoformat())}. Relative order only; not an approval probability. "
        "Availability may have changed since the assessment.</p>"
    )
    try:
        ranked = rank(result.results, result.opportunities, as_of=result.updated_at)
    except ValueError:
        return blocks + ["<p>Ranking unavailable: saved checks are incomplete or inconsistent.</p>"]
    if not ranked:
        blocks.append("<p>No rankable opportunities in the saved assessment.</p>")
    for item in ranked:
        blocks.extend([
            f"<h3>Rank {safe(item.rank)}: {safe(item.title)}</h3>",
            table([
                ("Opportunity type", item.opportunity_type),
                ("Eligibility", item.eligibility_status.replace("_", " ")),
                ("Availability", item.availability),
                ("Mandatory checks", f"{item.mandatory_passed} of {item.mandatory_total}"),
                ("Missing or unconfirmed documents", ", ".join(item.missing_documents) or "None reported"),
            ]),
        ])
        blocks.extend(f"<p>{safe(reason)}</p>" for reason in item.reasons)
    ranked_ids = {item.opportunity_id for item in ranked}
    excluded = [o.title for o in result.opportunities if o.opportunity_id not in ranked_ids]
    if excluded:
        blocks.append(f"<p>Excluded (closed or expired): {safe('; '.join(excluded))}</p>")
    return blocks


def advanced_finance_blocks(finance: AdvancedFinanceResponse | None) -> list[str]:
    blocks = ["<h3>4a. Saved advanced financial analysis</h3>"]
    if finance is None:
        return blocks + ["<p>No advanced financial analysis saved for this assessment. "
                         "Save a new scenario from Financial Analysis to include it.</p>"]
    a = finance.assumptions
    s = a.scenario
    blocks.extend([
        "<p>Calculated on the server from the inputs saved with this assessment.</p>",
        table([
            ("Principal (LKR)", s.principal_lkr),
            ("Annual interest (%)", s.annual_interest_rate_pct),
            ("Repayment (months)", s.months),
            ("Monthly revenue (LKR)", s.monthly_revenue_lkr),
            ("Monthly operating expenses (LKR)", s.monthly_cost_lkr),
            ("Existing monthly debt payments (LKR)", a.existing_debt_payment_lkr),
            ("New monthly payment (LKR)", finance.loan.monthly_payment_lkr),
            ("Total interest (LKR)", finance.loan.total_interest_lkr),
            ("Monthly cash after new loan, before existing debt (LKR)", finance.loan.monthly_cash_flow_after_payment_lkr),
        ]),
        "<h3>Break-even analysis</h3>",
    ])
    if a.break_even:
        b = a.break_even
        blocks.append(table([
            ("Monthly fixed costs (LKR)", b.monthly_fixed_cost_lkr),
            ("Unit selling price (LKR)", b.unit_selling_price_lkr),
            ("Unit variable cost (LKR)", b.unit_variable_cost_lkr),
            ("Break-even units per month", finance.break_even_units),
        ]))
    else:
        blocks.append("<p>Not requested.</p>")

    blocks.append("<h3>Affordability</h3>")
    if finance.affordability:
        f = finance.affordability
        blocks.append(table([
            ("Operating cash (LKR)", f.operating_cash_lkr),
            ("Total monthly debt payments (LKR)", f.total_debt_payment_lkr),
            ("Cash after all debt (LKR)", f.remaining_cash_lkr),
            ("Debt coverage ratio", f.coverage_ratio),
        ]))
    else:
        blocks.append("<p>Not assessed; required inputs unavailable.</p>")

    blocks.append("<h3>Capital requirement</h3>")
    if a.capital:
        c = a.capital
        blocks.append(table([
            ("Startup costs (LKR)", c.startup_cost_lkr),
            ("Operating reserve (months)", c.reserve_months),
            ("Available capital (LKR)", c.available_capital_lkr),
        ]))
        if finance.capital_requirement:
            f = finance.capital_requirement
            blocks.append(table([
                ("Operating reserve (LKR)", f.operating_reserve_lkr),
                ("Total capital required (LKR)", f.total_required_lkr),
                ("Funding gap (LKR)", f.funding_gap_lkr),
            ]))
        else:
            blocks.append("<p>Not assessed; required inputs unavailable.</p>")
    else:
        blocks.append("<p>Not requested.</p>")

    blocks.append("<h3>Multi-month cash flow projection</h3>")
    if a.projection:
        p = a.projection
        blocks.append(table([
            ("Opening cash (LKR)", p.opening_cash_lkr),
            ("Projection duration (months)", p.months),
        ]))
        if finance.cash_flow_projection:
            blocks.append(table([
                (f"Month {point.month} closing cash (LKR)", point.closing_cash_lkr)
                for point in finance.cash_flow_projection
            ]))
            blocks.append(f"<p>Final projected balance (LKR): {safe(finance.cash_flow_projection[-1].closing_cash_lkr)}</p>")
        else:
            blocks.append("<p>Not assessed; required inputs unavailable.</p>")
    else:
        blocks.append("<p>Not requested.</p>")

    blocks.extend(f'<p class="warning">{safe(w)}</p>' for w in finance.warnings)
    blocks.append(f"<p>{safe(finance.disclaimer)}</p>")
    return blocks


def report_body(
    profile: BusinessProfile, result: AssessmentResponse,
    advanced_finance: AdvancedFinanceResponse | None = None,
) -> str:
    name = profile.business_name or "Business Assessment"
    title = f"Viyora - {name}"
    blocks = [
        f"<h1>{safe(title)}</h1>",
        f"<p>Run: {safe(result.run_id)} | State: {safe(result.state)} | Mode: {safe(result.data_mode)}</p>",
        f"<p>Assessment updated: {safe(result.updated_at.isoformat())}</p>",
        f"<p>{safe(result.disclaimer)}</p>",
    ]
    if result.data_mode == "demo":
        blocks.append('<p class="warning"><strong>DEMO: Synthetic assessment. Not verified real-world advice.</strong></p>')
    for warning in result.warnings:
        blocks.append(f'<p class="warning">{safe(warning)}</p>')

    registered = "Unknown" if profile.registered is None else "Yes" if profile.registered else "No"
    documents = None if profile.documents is None else ", ".join(profile.documents) or "None declared"
    blocks.extend(["<h2>1. Business profile at assessment time</h2>", table([
        ("Business name", name), ("Sector", profile.sector), ("District", profile.district),
        ("Business stage", profile.business_stage), ("Registered", registered),
        ("Business idea", profile.idea), ("Years operating", profile.years_operating),
        ("Available capital (LKR)", profile.capital_lkr),
        ("Requested loan (LKR)", profile.loan_request_lkr),
        ("Monthly revenue (LKR)", profile.monthly_revenue_lkr),
        ("Monthly expenses (LKR)", profile.monthly_cost_lkr),
        ("Declared documents", documents),
    ])])

    blocks.append("<h2>2. Eligibility and source evidence</h2>")
    lookup = {o.opportunity_id: o for o in result.opportunities}
    if not result.results:
        blocks.append("<p>No eligibility results returned.</p>")
    for item in result.results:
        opp = lookup.get(item.opportunity_id)
        blocks.append(f"<h3>{safe(opp.title if opp else item.opportunity_id)}</h3><p>Status: {safe(item.status)}</p>")
        if opp:
            blocks.append(f"<p>Provider: {safe(opp.provider)} | Availability: {safe(opp.state)} | Deadline: {safe(opp.deadline_at)}</p>")
        for check in item.checks:
            blocks.append(f"<p>{safe(check.rule_id)}: <strong>{safe(check.status)}</strong> - {safe(check.reason)} "
                          f"[Evidence: {safe(', '.join(check.evidence_ids) or None)}]</p>")
        for evidence in (opp.evidence if opp else []):
            blocks.append(
                f'<div class="evidence"><p>Evidence {safe(evidence.evidence_id)}: {source(evidence.source_url)}'
                f' | {location(evidence)} | Retrieved {safe(evidence.retrieved_at.isoformat())}</p>'
                f'<p>{safe(evidence.quote)}</p></div>'
            )
        if item.missing_documents:
            blocks.append(f"<p>Missing: {safe(', '.join(item.missing_documents))}</p>")
        for warning in item.warnings:
            blocks.append(f"<p>{safe(warning)}</p>")

    blocks.extend(ranking_blocks(result))

    missing_docs = sorted({doc for item in result.results for doc in item.missing_documents})
    blocks.extend(["<h2>3. Missing documents</h2>",
                   f"<p>{safe(', '.join(missing_docs)) if missing_docs else 'No missing documents reported by the available checks.'}</p>"])

    blocks.append("<h2>4. Illustrative financial scenarios</h2>")
    if not result.financial_scenarios:
        blocks.append("<p>No backend financial scenario returned for this run.</p>")
    for f in result.financial_scenarios:
        a = f.assumptions
        blocks.append(table([
            ("Principal (LKR)", a.principal_lkr), ("Annual interest (%)", a.annual_interest_rate_pct),
            ("Months", a.months), ("Monthly revenue (LKR)", a.monthly_revenue_lkr),
            ("Monthly expenses (LKR)", a.monthly_cost_lkr),
            ("Monthly payment (LKR)", f.monthly_payment_lkr),
            ("Total interest (LKR)", f.total_interest_lkr),
            ("Cash flow after payment (LKR)", f.monthly_cash_flow_after_payment_lkr),
        ]))
        blocks.append(f"<p>{safe(f.disclaimer)}</p>")

    blocks.extend(advanced_finance_blocks(advanced_finance))

    blocks.append("<h2>5. Business readiness</h2>")
    if not result.readiness:
        blocks.append("<p>Not assessed - no readiness steps returned.</p>")
    for step in result.readiness:
        blocks.append(f"<p>{safe(step.action)} - {safe(step.state)} | {source(step.source_url)}</p>")

    blocks.append("<h2>6. Observed competitors</h2>")
    if not result.competitors:
        blocks.append("<p>No competitor records returned. This does not establish that no competitors exist.</p>")
    for item in result.competitors:
        blocks.append(f"<p>{safe(item.name)} ({safe(item.category)}) | {source(item.source_url)}</p>")

    return "".join(blocks)


def render_report(
    profile: BusinessProfile, result: AssessmentResponse,
    advanced_finance: AdvancedFinanceResponse | None = None,
) -> str:
    title = f"Viyora - {profile.business_name or 'Business Assessment'}"
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
        f"<title>{safe(title)}</title><style>{REPORT_CSS}</style></head><body>"
        + report_body(profile, result, advanced_finance) + "</body></html>"
    )
