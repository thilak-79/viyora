import { useState } from 'react'
import { apiClient } from '@/lib/api'
import { Link } from 'react-router-dom'
import { Download, ExternalLink } from 'lucide-react'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery, useAssessmentReportQuery } from '@/hooks/useAssessment'
import { formatEligibilityStatus } from '@/lib/labels'

function formatLkr(val: number | null | undefined): string {
  if (val === null || val === undefined) return 'Unavailable (null)'
  return `LKR ${val.toLocaleString()}`
}

export function ReportsPage() {
  const { profile, runId, dataSourceMode } = useProfile()
  const showBackendReport: boolean = dataSourceMode === 'api'
  const assessment = useAssessmentQuery(dataSourceMode === 'api' ? runId : null)
  const reportRunId = dataSourceMode === 'api' &&
    assessment.data && assessment.data.run_id === runId &&
    ['completed', 'partial', 'failed'].includes(assessment.data.state)
    ? runId
    : null
  const liveReport = useAssessmentReportQuery(reportRunId)
  const reportHtml = reportRunId && !liveReport.isError && !liveReport.isFetching
    ? liveReport.data
    : undefined
  const [pdfDownloading, setPdfDownloading] = useState(false)
  const [pdfError, setPdfError] = useState<string | null>(null)

  const handlePrintPdf = async () => {
    if (!reportRunId || !reportHtml || pdfDownloading) return

    setPdfDownloading(true)
    setPdfError(null)

    try {
      const blob = await apiClient.getAssessmentReportPdf(reportRunId)

      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')

      a.href = url
      a.download = `viyora-report-${reportRunId}.pdf`

      document.body.appendChild(a)
      a.click()
      a.remove()

      window.setTimeout(() => {
        URL.revokeObjectURL(url)
      }, 60000)

    } catch (error) {
      setPdfError(
        error instanceof Error
          ? error.message
          : 'Unable to download PDF report.',
      )
    } finally {
      setPdfDownloading(false)
    }
  }

  const handleDownloadHtml = () => {
    if (!reportRunId || !reportHtml) return

    const blob = new Blob(
      [reportHtml],
      { type: 'text/html;charset=utf-8' },
    )

    const url = URL.createObjectURL(blob)

    const a = document.createElement('a')
    a.href = url
    a.download = `viyora-report-${reportRunId}.html`

    document.body.appendChild(a)
    a.click()
    a.remove()

    window.setTimeout(() => {
      URL.revokeObjectURL(url)
    }, 60000)
  }

  if (dataSourceMode === 'api' && !runId) {
    return (
      <Card>
        <CardContent className="py-12 text-center space-y-3">
          <p className="text-sm font-medium text-foreground">No active assessment report</p>
          <p className="text-xs text-muted-foreground">
            Save your Business Profile to run an assessment and generate a print-ready report.
          </p>
          <Link to="/business-profile" className={buttonVariants({ size: 'sm' })}>
            Go to Business Profile
          </Link>
        </CardContent>
      </Card>
    )
  }

  const liveData = dataSourceMode === 'api' ? assessment.data : undefined
  const missingDocs = liveData
    ? Array.from(new Set(liveData.results.flatMap((r) => r.missing_documents)))
    : []
  const allEvidence = liveData ? liveData.opportunities.flatMap((o) => o.evidence) : []

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Action Bar (hidden in print) */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between print:hidden">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">
              Assessment Report
            </h2>

            <Badge variant="outline" className="text-xs">
              {dataSourceMode === 'mock' ? 'Mock Preview' : 'Print-Ready'}
            </Badge>
          </div>

          <p className="mt-1 text-sm text-muted-foreground">
            Comprehensive Viyora assessment summary for review.
          </p>

          <p className="mt-1 text-xs text-muted-foreground">
            Exports use the saved assessment snapshot. Select Export PDF
            to download the generated report directly.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            onClick={handleDownloadHtml}
            disabled={!reportHtml}
          >
            <Download className="h-4 w-4 mr-2" />
            Export HTML
          </Button>

          <Button
            onClick={handlePrintPdf}
            disabled={
              !reportRunId ||
              !reportHtml ||
              pdfDownloading
            }
          >
            <Download className="h-4 w-4 mr-2" />

            {pdfDownloading
              ? 'Downloading...'
              : 'Export PDF'}
          </Button>
        </div>
      </div>

      {/* PDF download error */}
      {pdfError && (
        <div
          role="alert"
          className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive print:hidden"
        >
          {pdfError}
        </div>
      )}

      {dataSourceMode === 'api' && (
        <div className="print:hidden">
          <AssessmentStateNotice
            runId={runId}
            isLoading={assessment.isLoading}
            isError={assessment.isError}
            error={assessment.error}
            data={assessment.data}
            onRetry={() => assessment.refetch()}
          />
        </div>
      )}

      {/* The API preview uses the same saved snapshot as both exports. */}
      {showBackendReport ? (
        <Card>
          <CardHeader>
            <CardTitle>Saved assessment report</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {reportHtml ? (
              <iframe title="Saved assessment report" srcDoc={reportHtml}
                sandbox="" className="h-[75vh] w-full rounded border border-border bg-white" />
            ) : liveReport.isError && reportRunId ? (
              <div role="alert" className="space-y-2 text-sm text-destructive">
                <p>{liveReport.error?.message ?? 'Unable to load report.'}</p>
                <Button variant="outline" onClick={() => liveReport.refetch()}>Retry report</Button>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                {reportRunId ? 'Loading saved report...' : 'The report will be available when the assessment finishes.'}
              </p>
            )}
          </CardContent>
        </Card>
      ) : (
      <Card className="print:border-none print:shadow-none">
        <CardHeader className="border-b border-border pb-6">
          <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-primary">
                Viyora Fintech Workspace
              </p>
              <CardTitle className="text-2xl mt-1">
                {profile?.business_name ?? 'Business Assessment Report'}
              </CardTitle>
              <CardDescription className="mt-1">
                Generated on {new Date().toLocaleDateString()} •{' '}
                {liveData ? `Run ${liveData.run_id.slice(0, 8)} (${liveData.state})` : 'Preliminary Assessment'}
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <Badge variant="outline">
                {dataSourceMode === 'mock' ? 'Mock Data' : `Mode: ${liveData?.data_mode ?? 'api'}`}
              </Badge>
              <Badge variant="outline">Null: Unavailable</Badge>
            </div>
          </div>
        </CardHeader>

        <CardContent className="pt-6 space-y-8">
          {/* 1. Business Profile */}
          <section className="space-y-3">
            <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
              1. Business Profile
            </h3>
            <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4 rounded-lg border border-border p-4 text-sm">
              <div>
                <dt className="text-xs text-muted-foreground">Sector</dt>
                <dd className="font-medium">{profile?.sector || 'Unavailable (null)'}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">District</dt>
                <dd className="font-medium">{profile?.district ?? 'Unavailable (null)'}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Stage &amp; Registration</dt>
                <dd className="font-medium capitalize">
                  {profile?.business_stage ?? 'Unavailable'} •{' '}
                  {profile?.registered === null || profile?.registered === undefined
                    ? 'Registration unknown'
                    : profile.registered
                      ? 'Registered'
                      : 'Not registered'}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Available Capital</dt>
                <dd className="font-medium tabular-nums">{formatLkr(profile?.capital_lkr)}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Requested Loan</dt>
                <dd className="font-medium tabular-nums">{formatLkr(profile?.loan_request_lkr)}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Years Operating</dt>
                <dd className="font-medium tabular-nums">
                  {profile?.years_operating !== null && profile?.years_operating !== undefined
                    ? `${profile.years_operating} years`
                    : 'Unavailable (null)'}
                </dd>
              </div>
            </dl>
          </section>

          <Separator />

          {/* 2. Financing & Tender Matches + Eligibility */}
          <section className="space-y-3">
            <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
              2. Financing, Tender Matches &amp; Eligibility
            </h3>
            {dataSourceMode === 'api' && (!liveData || liveData.results.length === 0) ? (
              <p className="text-sm text-muted-foreground">
                No eligibility results available for this assessment run.
              </p>
            ) : (
              <div className="rounded-lg border border-border overflow-hidden">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Opportunity</TableHead>
                      <TableHead>Provider</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Preliminary Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {liveData
                      ? liveData.results.map((res) => {
                          const opp = liveData.opportunities.find(
                            (o) => o.opportunity_id === res.opportunity_id,
                          )
                          return (
                            <TableRow key={res.opportunity_id}>
                              <TableCell className="font-medium">
                                {opp?.title ?? res.opportunity_id}
                              </TableCell>
                              <TableCell>{opp?.provider ?? '—'}</TableCell>
                              <TableCell className="capitalize">{opp?.type ?? '—'}</TableCell>
                              <TableCell>
                                <Badge variant="secondary">
                                  {formatEligibilityStatus(res.status)}
                                </Badge>
                              </TableCell>
                            </TableRow>
                          )
                        })
                      : (
                        <TableRow>
                          <TableCell className="font-medium">SME Green Growth Credit Line</TableCell>
                          <TableCell>National Development Bank</TableCell>
                          <TableCell>Financing</TableCell>
                          <TableCell>
                            <Badge variant="default">Potentially Eligible</Badge>
                          </TableCell>
                        </TableRow>
                      )}
                  </TableBody>
                </Table>
              </div>
            )}
          </section>

          <Separator />

          {/* 3. Financial Snapshot & Missing Documents */}
          <section className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            <div className="space-y-2">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                3. Financial Snapshot
              </h3>
              <div className="rounded-lg border border-border p-4 space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Monthly Revenue</span>
                  <span className="font-medium tabular-nums">
                    {formatLkr(profile?.monthly_revenue_lkr)}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Monthly Expenses</span>
                  <span className="font-medium tabular-nums">
                    {formatLkr(profile?.monthly_cost_lkr)}
                  </span>
                </div>
              </div>
            </div>

            <div className="space-y-2">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                4. Missing Documents
              </h3>
              {dataSourceMode === 'api' && missingDocs.length === 0 ? (
                <p className="rounded-lg border border-border p-4 text-sm text-muted-foreground">
                  No missing documents reported.
                </p>
              ) : (
                <ul className="rounded-lg border border-border p-4 list-disc pl-8 space-y-1 text-sm">
                  {(dataSourceMode === 'api'
                    ? missingDocs
                    : ['Bank Statements (6 Months)', 'Audited Financial Statements']
                  ).map((doc) => (
                    <li key={doc}>{doc}</li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          <Separator />

          {/* 5. Source Citations */}
          <section className="space-y-2">
            <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
              5. Source Citations
            </h3>
            {dataSourceMode === 'api' && allEvidence.length === 0 ? (
              <p className="text-xs text-muted-foreground">No source citations available.</p>
            ) : (
              <ul className="space-y-1.5 text-xs text-muted-foreground">
                {allEvidence.map((ev) => (
                  <li key={ev.evidence_id}>
                    <a
                      href={ev.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-primary hover:underline inline-flex items-center gap-1"
                    >
                      {ev.section ?? ev.source_id}
                      <ExternalLink className="h-3 w-3" />
                    </a>{' '}
                    (Retrieved {new Date(ev.retrieved_at).toLocaleDateString()})
                  </li>
                ))}
              </ul>
            )}
          </section>
        </CardContent>
      </Card>
      )}
    </div>
  )
}
