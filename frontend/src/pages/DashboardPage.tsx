import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  FileText,
  Landmark,
  RefreshCw,
  TrendingUp,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery } from '@/hooks/useAssessment'
import { formatEligibilityStatus } from '@/lib/labels'
import type { ProfileInput } from '@/types/profile'

type ViewState = 'ready' | 'loading' | 'error'

const MOCK_ASSESSMENT = {
  isDemo: true,
  lastRunAt: 'Demo Snapshot',
  financingMatches: [
    {
      id: 'opp-sme-green-01',
      title: 'SME Green Growth Credit Line',
      provider: 'National Development Bank',
      status: 'potentially_eligible' as const,
      maxAmountLkr: 15_000_000,
    },
    {
      id: 'opp-export-dev-02',
      title: 'Export Working Capital Facility',
      provider: 'Commercial Bank SME Desk',
      status: 'insufficient_information' as const,
      maxAmountLkr: 10_000_000,
    },
  ],
  tenderMatches: [
    {
      id: 'tnd-agri-2026-04',
      title: 'Regional Supply & Packaging Contract',
      provider: 'Ministry of Agriculture',
      status: 'potentially_eligible' as const,
      deadline: '2027-01-18',
    },
    {
      id: 'tnd-ict-2026-11',
      title: 'Municipal Digital Portal Modernization',
      provider: 'Western Provincial Council',
      status: 'potentially_ineligible' as const,
      deadline: '2027-02-02',
    },
  ],
  pendingTasks: [
    { id: 'task-1', title: 'Upload 6-month bank statements', priority: 'High', route: '/business-readiness' },
    { id: 'task-2', title: 'Confirm Tax Identification Number (TIN)', priority: 'Medium', route: '/business-profile' },
    { id: 'task-3', title: 'Review debt-service coverage ratio', priority: 'Low', route: '/financial-analysis' },
  ],
}

function computeProfileCompletion(profile: ProfileInput | null): {
  completed: number
  total: number
  pct: number
} {
  const total = 12
  if (!profile) return { completed: 0, total, pct: 0 }

  let completed = 0
  if (profile.business_name) completed++
  if (profile.sector) completed++
  if (profile.idea) completed++
  if (profile.district) completed++
  if (profile.business_stage) completed++
  if (profile.registered !== null) completed++
  if (profile.capital_lkr !== null) completed++
  if (profile.loan_request_lkr !== null) completed++
  if (profile.monthly_revenue_lkr !== null) completed++
  if (profile.monthly_cost_lkr !== null) completed++
  if (profile.years_operating !== null) completed++
  if (profile.documents !== null && profile.documents.length > 0) completed++

  return { completed, total, pct: Math.round((completed / total) * 100) }
}

function formatLkr(val: number | null | undefined): string {
  if (val === null || val === undefined) return 'Not provided'
  return `LKR ${val.toLocaleString()}`
}

export function DashboardPage() {
  const { profile, runId, dataSourceMode } = useProfile()
  const assessment = useAssessmentQuery(dataSourceMode === 'api' ? runId : null)
  const [viewState, setViewState] = useState<ViewState>('ready')

  const liveData = dataSourceMode === 'api' ? assessment.data : undefined
  const completion = computeProfileCompletion(profile)

  const pendingTasks =
    dataSourceMode === 'mock'
      ? MOCK_ASSESSMENT.pendingTasks
      : liveData &&
          !assessment.isError &&
          (
            liveData.state === 'completed' ||
            liveData.state === 'partial'
          )
        ? [
            ...Array.from(
              new Set(
                liveData.results.flatMap(
                  (result) => result.missing_documents,
                ),
              ),
            ).map((document) => ({
              id: `doc:${document}`,
              title: `Provide ${document.replace(/_/g, ' ')}`,
              priority: 'High',
              route: '/business-profile',
            })),

            ...liveData.readiness
              .filter((step) => step.state !== 'completed')
              .map((step) => ({
                id: `readiness:${step.step_id}`,
                title: step.action,
                priority:
                  step.state === 'missing' ? 'High' : 'Medium',
                route: '/business-readiness',
              })),
          ]
        : []

  if (viewState === 'loading') {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div className="space-y-2">
            <Skeleton className="h-7 w-56" />
            <Skeleton className="h-4 w-80" />
          </div>
          <Skeleton className="h-9 w-32" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Card key={i}>
              <CardHeader className="pb-2">
                <Skeleton className="h-4 w-28" />
              </CardHeader>
              <CardContent className="space-y-2">
                <Skeleton className="h-8 w-20" />
                <Skeleton className="h-3 w-full" />
              </CardContent>
            </Card>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Skeleton className="h-64 lg:col-span-2 rounded-xl" />
          <Skeleton className="h-64 rounded-xl" />
        </div>
      </div>
    )
  }

  if (viewState === 'error') {
    return (
      <Card className="border-destructive/30">
        <CardHeader>
          <div className="flex items-center gap-2 text-destructive">
            <AlertCircle className="h-5 w-5" />
            <CardTitle>Unable to load dashboard summary</CardTitle>
          </div>
          <CardDescription>
            A simulated connection error occurred while refreshing assessment metrics.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button onClick={() => setViewState('ready')}>
            <RefreshCw className="h-4 w-4 mr-2" />
            Retry
          </Button>
        </CardContent>
      </Card>
    )
  }

  const netMonthly =
    profile?.monthly_revenue_lkr !== null &&
    profile?.monthly_revenue_lkr !== undefined &&
    profile?.monthly_cost_lkr !== null &&
    profile?.monthly_cost_lkr !== undefined
      ? profile.monthly_revenue_lkr - profile.monthly_cost_lkr
      : null

  return (
    <div className="space-y-6">
      {/* Header & Demo State Controls */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">
              {profile?.business_name ? profile.business_name : 'Welcome to Viyora'}
            </h2>
            <Badge variant="outline" className="text-xs">
              {dataSourceMode === 'mock'
                ? 'Mock Data'
                : !liveData
                  ? 'Awaiting assessment'
                  : liveData.data_mode === 'demo'
                    ? 'Demo Data'
                    : 'Live Data'}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            {profile
              ? `${profile.sector}${profile.district ? ` • ${profile.district}` : ''} • ${
                  profile.business_stage === 'operating' ? 'Operating' : 'Idea Stage'
                }`
              : 'Complete your business profile to personalize financing, tender, and readiness insights.'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={
              dataSourceMode === 'api' &&
              (!runId || assessment.isFetching)
            }
            onClick={() => {
              if (dataSourceMode === 'api') {
                if (runId) void assessment.refetch()
              } else {
                setViewState('loading')
                setTimeout(() => setViewState('ready'), 600)
              }
            }}
          >
            <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
            Refresh
          </Button>
          <Link to="/business-profile" className={buttonVariants({ size: 'sm' })}>
            {profile ? 'Edit Profile' : 'Setup Profile'}
            <ArrowRight className="h-3.5 w-3.5 ml-1.5" />
          </Link>
        </div>
      </div>

      {/* Live Assessment Polling / Error / Partial Banner */}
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

      {/* Empty Profile Callout */}
      {!profile && (
        <Card className="border-banner bg-banner text-banner-foreground shadow-sm">
          <CardContent className="pt-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <Building2 className="h-5 w-5 text-gold mt-0.5 shrink-0" />
              <div>
                <p className="text-sm font-semibold text-banner-foreground">
                  No business profile saved yet
                </p>
                <p className="text-xs text-banner-foreground/80 mt-0.5">
                  Add your sector, stage, and financial details to unlock tailored eligibility checks.
                </p>
              </div>
            </div>
            <Link
              to="/business-profile"
              className={buttonVariants({
                size: 'sm',
                className: 'shrink-0 bg-gold text-gold-foreground hover:bg-gold/90',
              })}
            >
              Start Business Profile
            </Link>
          </CardContent>
        </Card>
      )}

      {/* KPI Summary Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Profile Completion</CardDescription>
            <CardTitle className="text-2xl tabular-nums">{completion.pct}%</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
              <div
                className="h-full bg-primary transition-all"
                style={{ width: `${completion.pct}%` }}
              />
            </div>
            <p className="mt-2 text-xs text-muted-foreground tabular-nums">
              {completion.completed} of {completion.total} fields provided
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Assessment Status</CardDescription>
            <CardTitle className="text-2xl flex items-center gap-2 capitalize">
              {liveData ? liveData.state : profile ? 'Ready' : 'Pending'}
              <Badge variant={liveData || profile ? 'default' : 'secondary'} className="text-xs font-normal">
                {liveData
                  ? liveData.data_mode === 'demo'
                    ? 'Demo Data'
                    : 'Live Data'
                  : MOCK_ASSESSMENT.lastRunAt}
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              {profile
                ? 'Baseline eligibility & readiness rules evaluated.'
                : 'Save your profile to run an assessment.'}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Financing Matches</CardDescription>
            <CardTitle className="text-2xl tabular-nums">
              {dataSourceMode === 'mock'
                ? MOCK_ASSESSMENT.financingMatches.length
                : !liveData || liveData.state === 'queued' || liveData.state === 'running'
                  ? '—'
                  : liveData.opportunities.filter((o) => o.type === 'loan').length}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Link
              to="/financing-discovery"
              className="text-xs font-medium text-primary hover:underline inline-flex items-center"
            >
              View financing programs <ArrowRight className="h-3 w-3 ml-1" />
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Tender Matches</CardDescription>
            <CardTitle className="text-2xl tabular-nums">
              {dataSourceMode === 'mock'
                ? MOCK_ASSESSMENT.tenderMatches.length
                : !liveData || liveData.state === 'queued' || liveData.state === 'running'
                  ? '—'
                  : liveData.opportunities.filter((o) => o.type === 'tender').length}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Link
              to="/tender-discovery"
              className="text-xs font-medium text-primary hover:underline inline-flex items-center"
            >
              Explore active tenders <ArrowRight className="h-3 w-3 ml-1" />
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Columns: Eligibility & Matches + Financial Overview */}
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle className="text-base">Eligibility Summary</CardTitle>
                <CardDescription>
                  Preliminary eligibility checks for financing and tender opportunities.
                </CardDescription>
              </div>
              <Link
                to="/eligibility-assessment"
                className={buttonVariants({ variant: 'outline', size: 'sm' })}
              >
                Details
              </Link>
            </CardHeader>
            <CardContent className="space-y-3">
              {dataSourceMode === 'mock' ? (
                [...MOCK_ASSESSMENT.financingMatches, ...MOCK_ASSESSMENT.tenderMatches].map(
                  (item) => (
                    <div
                      key={item.id}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border border-border p-3"
                    >
                      <div>
                        <p className="text-sm font-medium text-foreground">{item.title}</p>
                        <p className="text-xs text-muted-foreground">{item.provider}</p>
                      </div>
                      <Badge
                        variant={
                          item.status === 'potentially_eligible'
                            ? 'default'
                            : item.status === 'insufficient_information'
                              ? 'secondary'
                              : 'outline'
                        }
                        className="w-fit"
                      >
                        {formatEligibilityStatus(item.status)}
                      </Badge>
                    </div>
                  ),
                )
              ) : !liveData || liveData.results.length === 0 ? (
                <p className="text-sm text-muted-foreground py-4 text-center">
                  No assessment results available yet.
                </p>
              ) : (
                liveData.results.map((res) => {
                  const opp = liveData.opportunities.find(
                    (o) => o.opportunity_id === res.opportunity_id,
                  )
                  return (
                    <div
                      key={res.opportunity_id}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border border-border p-3"
                    >
                      <div>
                        <p className="text-sm font-medium text-foreground">
                          {opp?.title ?? res.opportunity_id}
                        </p>
                        <p className="text-xs text-muted-foreground">{opp?.provider ?? 'Provider'}</p>
                      </div>
                      <Badge
                        variant={
                          res.status === 'potentially_eligible'
                            ? 'default'
                            : res.status === 'insufficient_information'
                              ? 'secondary'
                              : 'outline'
                        }
                        className="w-fit"
                      >
                        {formatEligibilityStatus(res.status)}
                      </Badge>
                    </div>
                  )
                })
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle className="text-base">Financial Overview</CardTitle>
                <CardDescription>
                  Snapshot from your business profile (unknown values shown as not provided)
                </CardDescription>
              </div>
              <Link
                to="/financial-analysis"
                className={buttonVariants({ variant: 'outline', size: 'sm' })}
              >
                <TrendingUp className="h-3.5 w-3.5 mr-1.5" />
                Analyze
              </Link>
            </CardHeader>
            <CardContent>
              <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="rounded-lg border border-border p-3">
                  <dt className="text-xs text-muted-foreground">Monthly Revenue</dt>
                  <dd className="mt-1 text-base font-semibold tabular-nums">
                    {formatLkr(profile?.monthly_revenue_lkr)}
                  </dd>
                </div>
                <div className="rounded-lg border border-border p-3">
                  <dt className="text-xs text-muted-foreground">Monthly Expenses</dt>
                  <dd className="mt-1 text-base font-semibold tabular-nums">
                    {formatLkr(profile?.monthly_cost_lkr)}
                  </dd>
                </div>
                <div className="rounded-lg border border-border p-3">
                  <dt className="text-xs text-muted-foreground">Estimated Net</dt>
                  <dd className="mt-1 text-base font-semibold tabular-nums">
                    {netMonthly !== null ? formatLkr(netMonthly) : 'Not provided'}
                  </dd>
                </div>
              </dl>
            </CardContent>
          </Card>
        </div>

        {/* Right Column: Pending Tasks & Quick Actions */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Pending Tasks</CardTitle>
              <CardDescription>Recommended next steps to improve readiness</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {pendingTasks.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No pending actions returned by the current assessment.
                </p>
              ) : pendingTasks.map((task) => (
                <Link
                  key={task.id}
                  to={task.route}
                  className="flex items-start justify-between gap-2 rounded-lg border border-border p-3 hover:bg-muted/50 transition-colors"
                >
                  <div className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-primary mt-0.5 shrink-0" />
                    <span className="text-sm text-foreground">{task.title}</span>
                  </div>
                  <Badge variant="outline" className="text-[11px] shrink-0">
                    {task.priority}
                  </Badge>
                </Link>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Quick Actions</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-2">
              <Link
                to="/financing-discovery"
                className={buttonVariants({ variant: 'outline', className: 'justify-start' })}
              >
                <Landmark className="h-4 w-4 mr-2" />
                Discover Financing
              </Link>
              <Link
                to="/tender-discovery"
                className={buttonVariants({ variant: 'outline', className: 'justify-start' })}
              >
                <Compass className="h-4 w-4 mr-2" />
                Browse Tenders
              </Link>
              <Link
                to="/eligibility-assessment"
                className={buttonVariants({ variant: 'outline', className: 'justify-start' })}
              >
                <ClipboardCheck className="h-4 w-4 mr-2" />
                Check Eligibility
              </Link>
              <Link
                to="/reports"
                className={buttonVariants({ variant: 'outline', className: 'justify-start' })}
              >
                <FileText className="h-4 w-4 mr-2" />
                Generate Report
              </Link>
              <Separator className="my-1" />
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="justify-start text-xs text-muted-foreground"
                onClick={() => setViewState('error')}
              >
                Simulate Error State
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
