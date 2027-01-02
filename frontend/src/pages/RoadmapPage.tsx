import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, Flag } from 'lucide-react'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { Badge } from '@/components/ui/badge'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery } from '@/hooks/useAssessment'
import { formatDocumentLabel } from '@/lib/labels'
import { cn } from '@/lib/utils'

interface RoadmapStepItem {
  id: string
  milestone: string
  title: string
  priority: 'High' | 'Medium' | 'Low'
  detail: string
}

const MOCK_ROADMAP: RoadmapStepItem[] = [
  {
    id: 'rm-1',
    milestone: 'Phase 1: Foundation',
    title: 'Complete Business Profile & Financial Baselines',
    priority: 'High',
    detail: 'Ensure sector, stage, and monthly revenue/cost figures are recorded.',
  },
  {
    id: 'rm-2',
    milestone: 'Phase 1: Foundation',
    title: 'Compile 6-Month Bank Statements & TIN Certificate',
    priority: 'High',
    detail: 'Required by most institutional lenders and public procurement portals.',
  },
  {
    id: 'rm-3',
    milestone: 'Phase 2: Qualification',
    title: 'Run Eligibility Checks on Top Financing Matches',
    priority: 'Medium',
    detail: 'Verify SME Green Growth Credit Line and working capital facilities.',
  },
  {
    id: 'rm-4',
    milestone: 'Phase 3: Execution',
    title: 'Submit Tender & Financing Applications',
    priority: 'Low',
    detail: 'Track deadlines and prepare supporting evidence packets.',
  },
]

export function RoadmapPage() {
  const { profile, runId, dataSourceMode } = useProfile()
  const assessment = useAssessmentQuery(dataSourceMode === 'api' ? runId : null)
  const [completedByAssessment, setCompletedByAssessment] =
    useState<Record<string, string[]>>({})

  const completionScope =
    dataSourceMode === 'mock'
      ? 'mock'
      : `api:${runId ?? 'none'}`

  const completed =
    completedByAssessment[completionScope] ??
    (dataSourceMode === 'mock' && profile ? ['rm-1'] : [])

  if (dataSourceMode === 'api' && !runId) {
    return (
      <Card>
        <CardContent className="py-12 text-center space-y-3">
          <p className="text-sm font-medium text-foreground">No active assessment yet</p>
          <p className="text-xs text-muted-foreground">
            Save your Business Profile to generate a prioritized roadmap from backend readiness and missing documents.
          </p>
          <Link to="/business-profile" className={buttonVariants({ size: 'sm' })}>
            Go to Business Profile
          </Link>
        </CardContent>
      </Card>
    )
  }

  const liveItems: RoadmapStepItem[] =
    dataSourceMode === 'api' && assessment.data
      ? [
          ...assessment.data.readiness.map((step) => ({
            id: step.step_id,
            milestone: step.state === 'completed' ? 'Completed' : 'Readiness Action',
            title: step.action,
            priority: (step.state === 'missing'
              ? 'High'
              : step.state === 'needs_review'
                ? 'Medium'
                : 'Low') as 'High' | 'Medium' | 'Low',
            detail: step.source_url ? `Reference: ${step.source_url}` : 'From assessment readiness.',
          })),
          ...Array.from(
            new Set(assessment.data.results.flatMap((r) => r.missing_documents)),
          ).map((doc) => ({
            id: `doc:${doc}`,
            milestone: 'Missing Document',
            title: `Provide ${formatDocumentLabel(doc)}`,
            priority: 'High' as const,
            detail: 'Required to resolve eligibility criteria.',
          })),
        ]
      : []

  const items = dataSourceMode === 'mock' ? MOCK_ROADMAP : liveItems

  const toggleStep = (id: string) => {
    setCompletedByAssessment((prev) => {
      const current = prev[completionScope] ?? completed

      const next = current.includes(id)
        ? current.filter((value) => value !== id)
        : [...current, id]

      return {
        ...prev,
        [completionScope]: next,
      }
    })
  }

  const completedCount = items.filter(
    (item) => completed.includes(item.id),
  ).length

  const pct =
    items.length > 0
      ? Math.round((completedCount / items.length) * 100)
      : 0

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">Roadmap</h2>
            <Badge variant="outline" className="text-xs">
              {dataSourceMode === 'mock'
                ? 'Mock Preview'
                : assessment.data?.data_mode === 'demo'
                  ? 'Demo Assessment'
                  : assessment.data?.data_mode === 'live'
                    ? 'Live Assessment'
                    : 'Assessment'}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            Prioritized milestones to unlock financing and tender eligibility.
          </p>

          <p className="mt-1 text-xs text-muted-foreground">
            Personal checklist progress only. Eligibility must be
            reassessed after updating your business profile.
          </p>
        </div>
        <Badge variant="default" className="w-fit tabular-nums">
          {completedCount} / {items.length} Marked ({pct}%)
        </Badge>
      </div>

      {dataSourceMode === 'api' && (
        <AssessmentStateNotice
          runId={runId}
          isLoading={assessment.isLoading}
          isError={assessment.isError}
          error={assessment.error}
          data={assessment.data}
          onRetry={() => assessment.refetch()}
        />
      )}

      <Card>
        <CardContent className="pt-6">
          <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
            <div className="h-full bg-primary transition-all duration-300" style={{ width: `${pct}%` }} />
          </div>
        </CardContent>
      </Card>

      <div className="space-y-3">
        {items.length === 0 ? (
          <Card>
            <CardContent className="py-10 text-center text-sm text-muted-foreground">
              No roadmap actions returned for this assessment run yet.
            </CardContent>
          </Card>
        ) : (
          items.map((item) => {
            const done = completed.includes(item.id)
            return (
              <Card
                key={item.id}
                className={cn(done ? 'border-primary/40 bg-accent/30' : 'border-border')}
              >
                <CardHeader className="pb-2">
                  <div className="flex items-start justify-between gap-3">
                    <button
                      type="button"
                      onClick={() => toggleStep(item.id)}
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
                        <div className="text-xs text-muted-foreground flex items-center gap-1 mb-0.5">
                          <Flag className="h-3 w-3" />
                          {item.milestone}
                        </div>
                        <CardTitle className="text-base">{item.title}</CardTitle>
                      </div>
                    </button>

                    <Badge
                      variant={
                        item.priority === 'High'
                          ? 'destructive'
                          : item.priority === 'Medium'
                            ? 'default'
                            : 'secondary'
                      }
                    >
                      {item.priority}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="pl-12">
                  <CardDescription>{item.detail}</CardDescription>
                </CardContent>
              </Card>
            )
          })
        )}
      </div>
    </div>
  )
}
