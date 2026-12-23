from html import escape
from app.schemas.models import AssessmentResponse, BusinessProfile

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

def safe(value):
    return escape("Unavailable" if value is None else str(value), quote=True)

def table(rows):
    return "<table><tbody>" + "".join(
        f"<tr><th>{safe(label)}</th><td>{safe(value)}</td></tr>"
        for label, value in rows
    ) + "</tbody></table>"

def source(url):
    if url is None:
        return "Unavailable"
    return f'<a href="{safe(url)}" rel="noreferrer noopener">{safe(url)}</a>'

def report_body(profile: BusinessProfile, result: AssessmentResponse) -> str:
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
            blocks.append(f"<p>{safe(check.rule_id)}: <strong>{safe(check.status)}</strong> - {safe(check.reason)}</p>")
        for evidence in (opp.evidence if opp else []):
            blocks.append(
                f'<div class="evidence"><p>Evidence {safe(evidence.evidence_id)}: {source(evidence.source_url)}'
                f' | Page {safe(evidence.page)} | Retrieved {safe(evidence.retrieved_at.isoformat())}</p>'
                f'<p>{safe(evidence.quote)}</p></div>'
            )
        if item.missing_documents:
            blocks.append(f"<p>Missing: {safe(', '.join(item.missing_documents))}</p>")
        for warning in item.warnings:
            blocks.append(f"<p>{safe(warning)}</p>")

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


def render_report(profile: BusinessProfile, result: AssessmentResponse) -> str:
    title = f"Viyora - {profile.business_name or 'Business Assessment'}"
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
        f"<title>{safe(title)}</title><style>{REPORT_CSS}</style></head><body>"
        + report_body(profile, result) + "</body></html>"
    )
