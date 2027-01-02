import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ExternalLink,
  FileWarning,
  HelpCircle,
  Info,
  XCircle,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery } from '@/hooks/useAssessment'

type RuleCheckStatus = 'pass' | 'fail' | 'unknown' | 'review_required'
type EligibilityStatus =
  | 'potentially_eligible'
  | 'potentially_ineligible'
  | 'insufficient_information'
  | 'closed'

interface MockEvidence {
  evidence_id: string
  source_id: string
  document_title: string
  source_url: string
  page: number | null
  quote: string
  retrieved_at: string
  section: string | null
}
const ruleLabels = new Map([
  ['demo_loan_r1', 'Business Registration'],
  ['demo_loan_r2', 'Business Plan'],
  ['demo_tender_r1', 'Business Registration'],
  ['demo_tender_r2', 'Supplier Registration'],
])

const documentLabels = new Map([
  ['business_registration', 'Business Registration'],
  ['business_plan', 'Business Plan'],
  ['supplier_registration', 'Supplier Registration'],
])

function formatCheckValue(value: unknown): string | null {
  if (value == null) return null

  if (typeof value === 'boolean') {
    return value ? 'Yes' : 'No'
  }

  if (Array.isArray(value)) {
    if (!value.length) return 'None'
    return value
      .map(v => formatCheckValue(v) ?? 'Unknown')
      .join(', ')
  }

  if (typeof value === 'string') {
    return documentLabels.get(value) ?? value
  }

  return String(value)
}

const demoSourceLabels = new Map([
  ['demo_loan_source', 'SME Loan Guidelines (Demo)'],
  ['demo_tender_source', 'Supplier Tender Guidelines (Demo)'],
])

function formatDemoReason(
  ruleId: string,
  status: string,
  reason: string,
): string {
  if (!reason.startsWith('Synthetic check:')) return reason

  const label = ruleLabels.get(ruleId)
  if (!label) return reason

  if (status === 'pass') return `${label} requirement met.`
  if (status === 'fail') return `${label} requirement not met.`
  return reason
}

interface MockRuleCheck {
  rule_id: string
  label: string
  status: RuleCheckStatus
  reason: string
  actual: string | null
  expected: string
  evidence_ids: string[]
}

interface MockEligibilityAssessment {
  opportunity_id: string
  opportunity_title: string
  opportunity_type: 'loan' | 'tender'
  provider: string
  status: EligibilityStatus
  checks: MockRuleCheck[]
  missing_documents: string[]
  next_actions: string[]
  evidence: MockEvidence[]
}

const MOCK_ASSESSMENTS: MockEligibilityAssessment[] = [
  {
    opportunity_id: 'opp-sme-green-01',
    opportunity_title: 'SME Green Growth Credit Line',
    opportunity_type: 'loan',
    provider: 'National Development Bank',
    status: 'potentially_eligible',
    checks: [
      {
        rule_id: 'rule-reg-01',
        label: 'Business Registration',
        status: 'pass',
        reason: 'Registered status satisfies institutional borrower criteria.',
        actual: 'Registered',
        expected: 'Registered = true',
        evidence_ids: ['ev-01'],
      },
      {
        rule_id: 'rule-yrs-02',
        label: 'Minimum Operating History',
        status: 'unknown',
        reason: 'Years operating is not yet provided in your business profile.',
        actual: null,
        expected: '>= 1 year',
        evidence_ids: ['ev-01'],
      },
      {
        rule_id: 'rule-loan-03',
        label: 'Requested Loan Ceiling',
        status: 'pass',
        reason: 'Requested amount is within the LKR 15,000,000 program limit.',
        actual: 'Within ceiling',
        expected: '<= LKR 15,000,000',
        evidence_ids: ['ev-02'],
      },
    ],
    missing_documents: ['Bank Statements (6 Months)', 'Environmental Compliance Checklist'],
    next_actions: [
      'Confirm years operating in Business Profile to resolve unknown criteria.',
      'Prepare 6-month bank statements for lender verification.',
    ],
    evidence: [
      {
        evidence_id: 'ev-01',
        source_id: 'ndb-sme-portal',
        document_title: 'NDB SME Green Growth Credit Guidelines 2026',
        source_url: 'https://example.org/ndb-green-credit',
        page: 4,
        quote: 'Applicants must be registered SMEs with at least 12 months of operations.',
        retrieved_at: '2026-12-20T09:00:00Z',
        section: 'Section 2.1 — Borrower Eligibility',
      },
      {
        evidence_id: 'ev-02',
        source_id: 'ndb-sme-portal',
        document_title: 'NDB SME Green Growth Credit Guidelines 2026',
        source_url: 'https://example.org/ndb-green-credit',
        page: 6,
        quote: 'Maximum facility size is capped at LKR 15,000,000 per enterprise.',
        retrieved_at: '2026-12-20T09:00:00Z',
        section: 'Section 3.2 — Facility Terms',
      },
    ],
  },
  {
    opportunity_id: 'tnd-ict-2026-11',
    opportunity_title: 'Municipal Digital Portal Modernization',
    opportunity_type: 'tender',
    provider: 'Western Provincial Council',
    status: 'potentially_ineligible',
    checks: [
      {
        rule_id: 'rule-tnd-01',
        label: 'Operating Tenure',
        status: 'fail',
        reason: 'Tender requires at least 3 years of continuous software delivery.',
        actual: 'Under 3 years',
        expected: '>= 3 years',
        evidence_ids: ['ev-tnd-01'],
      },
      {
        rule_id: 'rule-tnd-02',
        label: 'Audited Financial Statements',
        status: 'review_required',
        reason: 'Manual verification of audited accounts is required by procurement committee.',
        actual: 'Not uploaded',
        expected: 'Last 2 fiscal years',
        evidence_ids: ['ev-tnd-01'],
      },
    ],
    missing_documents: ['Audited Financial Statements', 'ICTAC Registration Certificate'],
    next_actions: [
      'Consider partnering with a qualifying prime contractor for this tender.',
      'Upload audited financial statements to improve future tender readiness.',
    ],
    evidence: [
      {
        evidence_id: 'ev-tnd-01',
        source_id: 'wpc-procurement',
        document_title: 'WPC RFP-2026-11 Qualification Document',
        source_url: 'https://example.org/tenders/wpc-2026-11',
        page: 11,
        quote: 'Bidders must demonstrate 3 years of continuous software delivery and submit audited accounts.',
        retrieved_at: '2026-12-20T16:00:00Z',
        section: 'Clause 4.3 — Mandatory Qualifications',
      },
    ],
  },
]

function statusIcon(status: RuleCheckStatus) {
  switch (status) {
    case 'pass':
      return <CheckCircle2 className="h-4 w-4 text-success shrink-0" />
    case 'fail':
      return <XCircle className="h-4 w-4 text-destructive shrink-0" />
    case 'unknown':
      return <HelpCircle className="h-4 w-4 text-warning shrink-0" />
    case 'review_required':
      return <AlertTriangle className="h-4 w-4 text-info shrink-0" />
  }
}

function statusBadgeVariant(
  status: EligibilityStatus | RuleCheckStatus,
): 'default' | 'secondary' | 'outline' | 'destructive' {
  if (status === 'potentially_eligible' || status === 'pass') return 'default'
  if (status === 'potentially_ineligible' || status === 'fail') return 'destructive'
  if (status === 'insufficient_information' || status === 'unknown') return 'secondary'
  return 'outline'
}

export function EligibilityAssessmentPage() {
  const { runId, dataSourceMode } = useProfile()
  const liveAssessment = useAssessmentQuery(dataSourceMode === 'api' ? runId : null)
  const [selectedId, setSelectedId] = useState(MOCK_ASSESSMENTS[0].opportunity_id)

  const liveAssessments: MockEligibilityAssessment[] =
    dataSourceMode === 'api' && liveAssessment.data
      ? liveAssessment.data.results.map((res) => {
          const opp = liveAssessment.data.opportunities.find(
            (o) => o.opportunity_id === res.opportunity_id,
          )
          return {
            opportunity_id: res.opportunity_id,
            opportunity_title: opp?.title ?? res.opportunity_id,
            opportunity_type: opp?.type ?? 'loan',
            provider: opp?.provider ?? 'Provider',
            status: res.status,
            checks: res.checks.map((c) => ({
              rule_id: c.rule_id,
              label: ruleLabels.get(c.rule_id) ?? c.rule_id,
              status: c.status,
              reason: liveAssessment.data?.data_mode === 'demo'
                ? formatDemoReason(c.rule_id, c.status, c.reason)
                : c.reason,
              actual: formatCheckValue(c.actual),
              expected: formatCheckValue(c.expected) ?? '—',
              evidence_ids: c.evidence_ids,
            })),
            missing_documents: res.missing_documents,
            next_actions: res.warnings,
            evidence: (opp?.evidence ?? []).map((ev) => ({
              evidence_id: ev.evidence_id,
              source_id: ev.source_id,
              document_title: demoSourceLabels.get(ev.source_id) ?? ev.section ?? ev.source_id,
              source_url: ev.source_url,
              page: ev.page,
              quote: ev.quote,
              retrieved_at: ev.retrieved_at,
              section: ev.section,
            })),
          }
        })
      : []

  const items = dataSourceMode === 'mock' ? MOCK_ASSESSMENTS : liveAssessments

  if (dataSourceMode === 'api' && !runId) {
    return (
      <Card>
        <CardContent className="py-12 text-center space-y-3">
          <p className="text-sm font-medium text-foreground">No active assessment yet</p>
          <p className="text-xs text-muted-foreground">
            Save your Business Profile to run an eligibility assessment.
          </p>
          <Link to="/business-profile" className={buttonVariants({ size: 'sm' })}>
            Go to Business Profile
          </Link>
        </CardContent>
      </Card>
    )
  }

  if (dataSourceMode === 'api' && items.length === 0) {
    return (
      <div className="space-y-4">
        <AssessmentStateNotice
          runId={runId}
          isLoading={liveAssessment.isLoading}
          isError={liveAssessment.isError}
          error={liveAssessment.error}
          data={liveAssessment.data}
          onRetry={() => liveAssessment.refetch()}
        />
        <Card>
          <CardContent className="py-12 text-center text-sm text-muted-foreground">
            No eligibility results returned for this assessment run yet.
          </CardContent>
        </Card>
      </div>
    )
  }

  const assessment = items.find((a) => a.opportunity_id === selectedId) ?? items[0]

  const discoveryRoute =
    assessment.opportunity_type === 'loan' ? '/financing-discovery' : '/tender-discovery'

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">
              Eligibility Assessment
            </h2>
            <Badge variant="outline" className="text-xs">
              {dataSourceMode === 'mock'
                ? 'Mock Data'
                : liveAssessment.data?.data_mode === 'demo'
                  ? 'Demo Data'
                  : liveAssessment.data?.data_mode === 'live'
                    ? 'Live Data'
                    : 'API Data'}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            Preliminary rule-by-rule evaluation against documented opportunity criteria.
          </p>
        </div>

        <div className="w-full min-w-0 sm:w-80 sm:shrink-0">
          <Select
            value={assessment.opportunity_id}
            onValueChange={(val) => val && setSelectedId(val)}
          >
            <SelectTrigger className="w-full min-w-0">
              <SelectValue className="min-w-0" placeholder="Select opportunity">
                <span className="truncate">{assessment.opportunity_title}</span>
              </SelectValue>
            </SelectTrigger>
            <SelectContent>
              {items.map((item) => (
                <SelectItem key={item.opportunity_id} value={item.opportunity_id}>
                  <span className="whitespace-normal break-words">
                    {item.opportunity_title}
                  </span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* Preliminary Disclaimer */}
      <div className="rounded-lg border border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground flex items-start gap-2.5">
        <Info className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <span>
          <strong className="text-foreground">Preliminary Assessment Only:</strong> Results reflect
          automated rule checks against available profile data and do not constitute guaranteed
          approval or final underwriting.
        </span>
      </div>

      {/* Summary Banner */}
      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <CardTitle className="text-lg">{assessment.opportunity_title}</CardTitle>
            <CardDescription>{assessment.provider}</CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <Badge
              variant={statusBadgeVariant(assessment.status)}
              className="capitalize text-xs px-3 py-1"
            >
              {assessment.status.replace(/_/g, ' ')}
            </Badge>
            <Link
              to={discoveryRoute}
              className={buttonVariants({ variant: 'outline', size: 'sm' })}
            >
              View Opportunity
              <ArrowRight className="h-3.5 w-3.5 ml-1.5" />
            </Link>
          </div>
        </CardHeader>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Columns: Rule Checks + Missing Docs & Next Actions */}
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Requirement Checks</CardTitle>
              <CardDescription>
                Individual passed, failed, unknown, and review-required criteria
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {assessment.checks.map((check) => (
                <div
                  key={check.rule_id}
                  className="rounded-lg border border-border p-4 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {statusIcon(check.status)}
                      <span className="text-sm font-medium text-foreground">{check.label}</span>
                    </div>
                    <Badge variant={statusBadgeVariant(check.status)} className="capitalize">
                      {check.status.replace(/_/g, ' ')}
                    </Badge>
                  </div>
                  <p className="text-sm text-muted-foreground">{check.reason}</p>
                  <div className="flex flex-wrap gap-4 text-xs text-muted-foreground pt-1">
                    <span>
                      Expected: <strong className="text-foreground">{check.expected}</strong>
                    </span>
                    <span>
                      Actual:{' '}
                      <strong className="text-foreground">
                        {check.actual ?? 'Not provided (unknown)'}
                      </strong>
                    </span>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-base flex items-center gap-2">
                  <FileWarning className="h-4 w-4 text-warning" />
                  Missing Documents
                </CardTitle>
              </CardHeader>
              <CardContent>
                {assessment.missing_documents.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No missing documents identified.</p>
                ) : (
                  <ul className="list-disc pl-5 space-y-1.5 text-sm text-foreground">
                    {assessment.missing_documents.map((doc) => (
                      <li key={doc}>{documentLabels.get(doc) ?? doc}</li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Recommended Next Actions</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <ul className="list-disc pl-5 space-y-1.5 text-sm text-muted-foreground">
                  {assessment.next_actions.map((action) => (
                    <li key={action}>{action}</li>
                  ))}
                </ul>
                <Separator />
                <Link
                  to="/business-profile"
                  className={buttonVariants({ variant: 'outline', size: 'sm', className: 'w-full' })}
                >
                  Update Business Profile
                </Link>
              </CardContent>
            </Card>
          </div>
        </div>

        {/* Right Column: Evidence Panel */}
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="text-base">Source Evidence</CardTitle>
            <CardDescription>
              Original source documents, page numbers, and retrieval timestamps
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {assessment.evidence.map((ev) => (
              <div
                key={ev.evidence_id}
                className="rounded-lg border border-border bg-muted/30 p-3.5 space-y-2 text-xs"
              >
                <div className="font-medium text-foreground">{ev.document_title}</div>
                {ev.section && <div className="text-muted-foreground">{ev.section}</div>}
                <p className="italic text-foreground">“{ev.quote}”</p>
                <div className="flex flex-wrap items-center justify-between gap-2 text-muted-foreground pt-1">
                  <span>{ev.page ? `Page ${ev.page}` : 'Page N/A'}</span>
                  <span>
                    Retrieved {new Date(ev.retrieved_at).toLocaleDateString()}
                  </span>
                </div>
                <a
                  href={ev.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-primary hover:underline inline-flex items-center gap-1 font-medium pt-1"
                >
                  Open Original Source
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
