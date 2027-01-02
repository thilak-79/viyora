import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, Check, ExternalLink, XCircle } from 'lucide-react'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { Badge } from '@/components/ui/badge'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery } from '@/hooks/useAssessment'
import { cn } from '@/lib/utils'

interface ReadinessItem {
  id: string
  title: string
  category: string
  requiredDoc: string
  sourceUrl: string
  sourceLabel: string
}

const READINESS_ITEMS: ReadinessItem[] = [
  {
    id: 'rd-1',
    title: 'Valid Business Registration (BR)',
    category: 'Legal',
    requiredDoc: 'Business Registration (BR)',
    sourceUrl: 'https://example.org/drc-registration',
    sourceLabel: 'Dept. of Registrar of Companies',
  },
  {
    id: 'rd-2',
    title: 'Tax Identification Number (TIN)',
    category: 'Tax',
    requiredDoc: 'Tax Identification Number (TIN)',
    sourceUrl: 'https://example.org/ird-tin',
    sourceLabel: 'Inland Revenue Department',
  },
  {
    id: 'rd-3',
    title: '6-Month Business Bank Statements',
    category: 'Financial',
    requiredDoc: 'Bank Statements (6 Months)',
    sourceUrl: 'https://example.org/sme-banking-docs',
    sourceLabel: 'SME Banking Guidelines',
  },
  {
    id: 'rd-4',
    title: 'Audited Financial Statements',
    category: 'Financial',
    requiredDoc: 'Audited Financial Statements',
    sourceUrl: 'https://example.org/ca-srilanka-standards',
    sourceLabel: 'Financial Reporting Standards',
  },
  {
    id: 'rd-5',
    title: 'Director / Owner NIC Verification',
    category: 'Identity',
    requiredDoc: 'NIC / Director Identification',
    sourceUrl: 'https://example.org/kyc-requirements',
    sourceLabel: 'KYC Compliance Notice',
  },
]

export function BusinessReadinessPage() {
  const { profile, runId, dataSourceMode } = useProfile()
  const assessment = useAssessmentQuery(dataSourceMode === 'api' ? runId : null)
  const [checkedIds, setCheckedIds] = useState<string[]>(() => {
    const docs = profile?.documents ?? []
    return READINESS_ITEMS.filter((item) => docs.includes(item.requiredDoc)).map((i) => i.id)
  })

  if (dataSourceMode === 'api' && !runId) {
    return (
      <Card>
        <CardContent className="py-12 text-center space-y-3">
          <p className="text-sm font-medium text-foreground">No active assessment yet</p>
          <p className="text-xs text-muted-foreground">
            Save your Business Profile to generate a live readiness checklist.
          </p>
          <Link to="/business-profile" className={buttonVariants({ size: 'sm' })}>
            Go to Business Profile
          </Link>
        </CardContent>
      </Card>
    )
  }

  if (dataSourceMode === 'api') {
    const steps = assessment.data?.readiness ?? []
    const completedCount = steps.filter((s) => s.state === 'completed').length
    const pct = steps.length > 0 ? Math.round((completedCount / steps.length) * 100) : 0

    return (
      <div className="space-y-6 max-w-4xl">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-2xl font-semibold tracking-tight text-foreground">
                Business Readiness
              </h2>
              <Badge variant="outline" className="text-xs">
                {assessment.data?.data_mode === 'demo'
                  ? 'Demo Assessment'
                  : assessment.data?.data_mode === 'live'
                    ? 'Live Assessment'
                    : 'Assessment Pending'}
              </Badge>
            </div>
            <p className="mt-1 text-sm text-muted-foreground">
              Compliance and documentation readiness from your latest assessment.
            </p>
          </div>
          <Badge variant={steps.length === 0 ? 'outline' : 'default'} className="w-fit tabular-nums">
            {steps.length === 0
              ? 'Not assessed'
              : `${completedCount} / ${steps.length} Completed (${pct}%)`}
          </Badge>
        </div>

        <AssessmentStateNotice
          runId={runId}
          isLoading={assessment.isLoading}
          isError={assessment.isError}
          error={assessment.error}
          data={assessment.data}
          onRetry={() => assessment.refetch()}
        />

        {steps.length > 0 && (
          <Card>
            <CardContent className="pt-6">
              <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
                <div
                  className="h-full bg-primary transition-all duration-300"
                  style={{ width: `${pct}%` }}
                />
              </div>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Readiness Steps</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {steps.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No readiness steps returned for this assessment run.
              </p>
            ) : (
              steps.map((step) => (
                <div
                  key={step.step_id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border border-border p-3.5"
                >
                  <div className="flex items-start gap-3">
                    {step.state === 'completed' ? (
                      <Check className="h-4 w-4 text-success mt-0.5 shrink-0" />
                    ) : step.state === 'missing' ? (
                      <XCircle className="h-4 w-4 text-destructive mt-0.5 shrink-0" />
                    ) : (
                      <AlertTriangle className="h-4 w-4 text-warning mt-0.5 shrink-0" />
                    )}
                    <span className="text-sm font-medium text-foreground">{step.action}</span>
                  </div>

                  <div className="flex items-center gap-2 pl-7 sm:pl-0">
                    <Badge
                      variant={
                        step.state === 'completed'
                          ? 'default'
                          : step.state === 'missing'
                            ? 'destructive'
                            : 'secondary'
                      }
                      className="capitalize"
                    >
                      {step.state.replace(/_/g, ' ')}
                    </Badge>
                    {step.source_url && (
                      <a
                        href={step.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-medium text-primary hover:underline inline-flex items-center gap-1"
                      >
                        Source <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    )
  }

  const toggleItem = (id: string) => {
    setCheckedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    )
  }

  const pct = Math.round((checkedIds.length / READINESS_ITEMS.length) * 100)

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">
              Business Readiness
            </h2>
            <Badge variant="outline" className="text-xs">
              Mock Checklist
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            Track compliance, required documents, and official regulatory references.
          </p>
        </div>
        <Badge variant="default" className="w-fit tabular-nums">
          {checkedIds.length} / {READINESS_ITEMS.length} Ready ({pct}%)
        </Badge>
      </div>

      <Card>
        <CardContent className="pt-6">
          <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
            <div className="h-full bg-primary transition-all duration-300" style={{ width: `${pct}%` }} />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Compliance &amp; Documentation Checklist</CardTitle>
          <CardDescription>
            Items matching your saved Business Profile documents are pre-checked
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {READINESS_ITEMS.map((item) => {
            const done = checkedIds.includes(item.id)
            return (
              <div
                key={item.id}
                className={cn(
                  'flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border p-3.5 transition-colors',
                  done ? 'border-primary/40 bg-accent/40' : 'border-border bg-card',
                )}
              >
                <button
                  type="button"
                  onClick={() => toggleItem(item.id)}
                  className="flex items-start gap-3 text-left"
                >
                  <span
                    className={cn(
                      'mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border',
                      done
                        ? 'border-primary bg-primary text-primary-foreground'
                        : 'border-input bg-background',
                    )}
                  >
                    {done && <Check className="h-3.5 w-3.5" />}
                  </span>
                  <div>
                    <p className="text-sm font-medium text-foreground">{item.title}</p>
                    <p className="text-xs text-muted-foreground">
                      Required: {item.requiredDoc}
                    </p>
                  </div>
                </button>

                <div className="flex items-center gap-2 pl-8 sm:pl-0">
                  <Badge variant="secondary">{item.category}</Badge>
                  <a
                    href={item.sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs font-medium text-primary hover:underline inline-flex items-center gap-1"
                  >
                    {item.sourceLabel}
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              </div>
            )
          })}
        </CardContent>
      </Card>
    </div>
  )
}
