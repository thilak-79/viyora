import { useMemo, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Info, Play } from 'lucide-react'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery, useCreateAssessmentMutation } from '@/hooks/useAssessment'

function formatLkr(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return 'Not provided'
  return `LKR ${Math.round(value).toLocaleString()}`
}

function parseOptionalInt(raw: string): number | null {
  const trimmed = raw.trim()
  if (trimmed === '') return null
  const num = Number(trimmed)
  if (!Number.isFinite(num) || !Number.isInteger(num)) return NaN
  return num
}

export function FinancialAnalysisPage() {
  const { profile, profileId, runId, dataSourceMode, setRunId } = useProfile()
  const assessment = useAssessmentQuery(dataSourceMode === 'api' ? runId : null)
  const createAssessment = useCreateAssessmentMutation()
  const [apiError, setApiError] = useState<string | null>(null)

  const [principal, setPrincipal] = useState(
    String(profile?.loan_request_lkr ?? 5_000_000),
  )
  const [annualRate, setAnnualRate] = useState('14.5')
  const [termMonths, setTermMonths] = useState('36')
  const [monthlyRevenue, setMonthlyRevenue] = useState(
    profile?.monthly_revenue_lkr !== null && profile?.monthly_revenue_lkr !== undefined
      ? String(profile.monthly_revenue_lkr)
      : '',
  )
  const [monthlyCost, setMonthlyCost] = useState(
    profile?.monthly_cost_lkr !== null && profile?.monthly_cost_lkr !== undefined
      ? String(profile.monthly_cost_lkr)
      : '',
  )
  const [submittedSignature, setSubmittedSignature] = useState<string | null>(null)

  const currentSignature = `${principal}|${annualRate}|${termMonths}|${monthlyRevenue}|${monthlyCost}`
  const isStale = submittedSignature !== null && submittedSignature !== currentSignature

  const parsed = useMemo(() => {
    const pTrim = principal.trim()
    const rTrim = annualRate.trim()
    const nTrim = termMonths.trim()

    const p = pTrim === '' ? NaN : Number(pTrim)
    const r = rTrim === '' ? NaN : Number(rTrim)
    const n = nTrim === '' ? NaN : Number(nTrim)
    const rev = parseOptionalInt(monthlyRevenue)
    const cost = parseOptionalInt(monthlyCost)

    const errors: Record<string, string> = {}
    if (pTrim === '' || !Number.isFinite(p) || !Number.isInteger(p) || p <= 0 || p > 1e12) {
      errors.principal = 'Enter a whole loan amount greater than 0.'
    }
    if (rTrim === '' || !Number.isFinite(r) || r < 0 || r > 100) {
      errors.annualRate = 'Interest rate must be between 0% and 100%.'
    }
    if (nTrim === '' || !Number.isFinite(n) || !Number.isInteger(n) || n < 1 || n > 600) {
      errors.termMonths = 'Repayment period must be 1 to 600 months.'
    }
    if (rev !== null && (Number.isNaN(rev) || rev < 0 || rev > 1e12)) {
      errors.monthlyRevenue = 'Monthly revenue must be a whole number >= 0.'
    }
    if (cost !== null && (Number.isNaN(cost) || cost < 0 || cost > 1e12)) {
      errors.monthlyCost = 'Monthly expenses must be a whole number >= 0.'
    }

    if (Object.keys(errors).length > 0) {
      return { valid: false as const, errors }
    }

    const monthlyRate = r / 100 / 12
    const monthlyPayment =
      monthlyRate === 0
        ? p / n
        : (p * (monthlyRate * Math.pow(1 + monthlyRate, n))) /
          (Math.pow(1 + monthlyRate, n) - 1)
    const totalRepayment = monthlyPayment * n
    const totalInterest = totalRepayment - p
    const netCashFlow = rev !== null && cost !== null ? rev - cost - monthlyPayment : null

    return {
      valid: true as const,
      errors,
      principal: p,
      annualRate: r,
      months: n,
      monthlyPayment,
      totalRepayment,
      totalInterest,
      revenue: rev,
      cost,
      netCashFlow,
    }
  }, [principal, annualRate, termMonths, monthlyRevenue, monthlyCost])

  const handleRunScenario = async () => {
    if (!parsed.valid || !profileId) return
    setApiError(null)
    try {
      const accepted = await createAssessment.mutateAsync({
        body: {
          profile_id: profileId,
          scenario: {
            principal_lkr: parsed.principal,
            annual_interest_rate_pct: parsed.annualRate,
            months: parsed.months,
            monthly_revenue_lkr: parsed.revenue,
            monthly_cost_lkr: parsed.cost,
          },
        },
      })
      setSubmittedSignature(currentSignature)
      setRunId(accepted.run_id)
    } catch (err) {
      setApiError(err instanceof Error ? err.message : 'Failed to submit financial scenario.')
    }
  }

  const backendScenario =
    dataSourceMode === 'api' && !isStale ? assessment.data?.financial_scenarios[0] : undefined

  const displayMetrics = useMemo(() => {
    if (dataSourceMode === 'api') {
      if (!backendScenario) return null
      const p = backendScenario.assumptions.principal_lkr
      const monthlyPayment = Number(backendScenario.monthly_payment_lkr)
      const totalInterest = Number(backendScenario.total_interest_lkr)
      const totalRepayment = p + totalInterest
      const netCashFlow =
        backendScenario.monthly_cash_flow_after_payment_lkr !== null
          ? Number(backendScenario.monthly_cash_flow_after_payment_lkr)
          : null
      return {
        principal: p,
        monthlyPayment,
        totalInterest,
        totalRepayment,
        revenue: backendScenario.assumptions.monthly_revenue_lkr ?? null,
        cost: backendScenario.assumptions.monthly_cost_lkr ?? null,
        netCashFlow,
        disclaimer: backendScenario.disclaimer,
      }
    }

    if (!parsed.valid) return null
    return {
      principal: parsed.principal,
      monthlyPayment: parsed.monthlyPayment,
      totalInterest: parsed.totalInterest,
      totalRepayment: parsed.totalRepayment,
      revenue: parsed.revenue,
      cost: parsed.cost,
      netCashFlow: parsed.netCashFlow,
      disclaimer:
        'Illustrative fixed-rate calculation; not a loan offer or approval.',
    }
  }, [dataSourceMode, backendScenario, parsed])

  const repaymentData = displayMetrics
    ? [
        { name: 'Principal', value: Math.round(displayMetrics.principal), color: 'oklch(0.495 0.135 162)' },
        { name: 'Total Interest', value: Math.round(displayMetrics.totalInterest), color: 'oklch(0.72 0.16 75)' },
      ]
    : []

  const cashFlowData = displayMetrics
    ? [
        ...(displayMetrics.revenue !== null
          ? [{ name: 'Revenue', amount: Math.round(displayMetrics.revenue) }]
          : []),
        ...(displayMetrics.cost !== null
          ? [{ name: 'Expenses', amount: Math.round(displayMetrics.cost) }]
          : []),
        { name: 'Installment', amount: Math.round(displayMetrics.monthlyPayment) },
        ...(displayMetrics.netCashFlow !== null
          ? [{ name: 'Net Cash Flow', amount: Math.round(displayMetrics.netCashFlow) }]
          : []),
      ]
    : []

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">
              Financial Analysis
            </h2>
            <Badge variant="outline" className="text-xs">
              {dataSourceMode === 'api' ? 'Backend Scenario' : 'Illustrative Estimate'}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            Interactive loan amortization and monthly cash-flow scenario modeling in LKR.
          </p>
        </div>

        {dataSourceMode === 'api' && (
          <Button
            size="sm"
            disabled={!parsed.valid || !profileId || createAssessment.isPending}
            onClick={handleRunScenario}
          >
            <Play className="h-3.5 w-3.5 mr-1.5" />
            {createAssessment.isPending ? 'Submitting...' : 'Run Backend Scenario'}
          </Button>
        )}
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

      {apiError && (
        <div
          role="alert"
          className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          {apiError}
        </div>
      )}

      <div className="rounded-lg border border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground flex items-start gap-2.5">
        <Info className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <span>
          <strong className="text-foreground">Illustrative Scenario:</strong>{' '}
          {displayMetrics?.disclaimer ??
            'Calculations use standard fixed-rate amortization and are not a binding credit offer.'}
        </span>
      </div>

      {/* Scenario Inputs */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Scenario Inputs</CardTitle>
          <CardDescription>
            Adjust loan terms (1–600 months) and optional operating figures to model repayment capacity
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="space-y-1.5">
              <Label htmlFor="principal">Loan Amount (LKR)</Label>
              <Input
                id="principal"
                type="number"
                min={1}
                value={principal}
                onChange={(e) => setPrincipal(e.target.value)}
              />
              {parsed.errors.principal && (
                <p className="text-xs text-destructive">{parsed.errors.principal}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="annualRate">Annual Interest (%)</Label>
              <Input
                id="annualRate"
                type="number"
                min={0}
                max={100}
                step="0.1"
                value={annualRate}
                onChange={(e) => setAnnualRate(e.target.value)}
              />
              {parsed.errors.annualRate && (
                <p className="text-xs text-destructive">{parsed.errors.annualRate}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="termMonths">Repayment (Months)</Label>
              <Input
                id="termMonths"
                type="number"
                min={1}
                max={600}
                step={1}
                value={termMonths}
                onChange={(e) => setTermMonths(e.target.value)}
              />
              {parsed.errors.termMonths && (
                <p className="text-xs text-destructive">{parsed.errors.termMonths}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="monthlyRevenue">Monthly Revenue (LKR)</Label>
              <Input
                id="monthlyRevenue"
                type="number"
                min={0}
                placeholder="Optional (null)"
                value={monthlyRevenue}
                onChange={(e) => setMonthlyRevenue(e.target.value)}
              />
              {parsed.errors.monthlyRevenue && (
                <p className="text-xs text-destructive">{parsed.errors.monthlyRevenue}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="monthlyCost">Monthly Expenses (LKR)</Label>
              <Input
                id="monthlyCost"
                type="number"
                min={0}
                placeholder="Optional (null)"
                value={monthlyCost}
                onChange={(e) => setMonthlyCost(e.target.value)}
              />
              {parsed.errors.monthlyCost && (
                <p className="text-xs text-destructive">{parsed.errors.monthlyCost}</p>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {dataSourceMode === 'api' && !displayMetrics && (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            {isStale
              ? 'Inputs changed. Click "Run Backend Scenario" to compute updated backend results.'
              : 'Submit a scenario to view backend financial results.'}
          </CardContent>
        </Card>
      )}

      {/* Summary KPIs */}
      {displayMetrics && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Est. Monthly Installment</CardDescription>
                <CardTitle className="text-xl tabular-nums">
                  {formatLkr(displayMetrics.monthlyPayment)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Interest</CardDescription>
                <CardTitle className="text-xl tabular-nums">
                  {formatLkr(displayMetrics.totalInterest)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Repayment</CardDescription>
                <CardTitle className="text-xl tabular-nums">
                  {formatLkr(displayMetrics.totalRepayment)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Projected Net Cash Flow</CardDescription>
                <CardTitle
                  className={`text-xl tabular-nums ${
                    displayMetrics.netCashFlow !== null && displayMetrics.netCashFlow < 0
                      ? 'text-destructive'
                      : 'text-foreground'
                  }`}
                >
                  {formatLkr(displayMetrics.netCashFlow)}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          {/* Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Repayment Breakdown</CardTitle>
                <CardDescription>Principal vs. total interest over loan term</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={repaymentData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={55}
                      outerRadius={85}
                      paddingAngle={3}
                    >
                      {repaymentData.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(val) => formatLkr(Number(val))} />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Monthly Cash Flow Projection</CardTitle>
                <CardDescription>Revenue, expenses, installment &amp; net position</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={cashFlowData}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis
                      tick={{ fontSize: 11 }}
                      tickFormatter={(v) => `${Math.round(Number(v) / 1000)}k`}
                    />
                    <Tooltip formatter={(val) => formatLkr(Number(val))} />
                    <Bar dataKey="amount" fill="oklch(0.495 0.135 162)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
