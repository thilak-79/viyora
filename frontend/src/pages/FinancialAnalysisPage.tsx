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

function formatLkr(value: number): string {
  return `LKR ${Math.round(value).toLocaleString()}`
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
    String(profile?.monthly_revenue_lkr ?? 1_200_000),
  )
  const [monthlyCost, setMonthlyCost] = useState(
    String(profile?.monthly_cost_lkr ?? 750_000),
  )

  const parsed = useMemo(() => {
    const p = Number(principal)
    const r = Number(annualRate)
    const n = Number(termMonths)
    const rev = Number(monthlyRevenue)
    const cost = Number(monthlyCost)

    const errors: Record<string, string> = {}
    if (!Number.isFinite(p) || p <= 0 || p > 1e12) {
      errors.principal = 'Enter a loan amount greater than 0.'
    }
    if (!Number.isFinite(r) || r < 0 || r > 100) {
      errors.annualRate = 'Interest rate must be between 0% and 100%.'
    }
    if (!Number.isFinite(n) || !Number.isInteger(n) || n < 1 || n > 360) {
      errors.termMonths = 'Repayment period must be 1 to 360 months.'
    }
    if (!Number.isFinite(rev) || rev < 0 || rev > 1e12) {
      errors.monthlyRevenue = 'Monthly revenue must be 0 or greater.'
    }
    if (!Number.isFinite(cost) || cost < 0 || cost > 1e12) {
      errors.monthlyCost = 'Monthly expenses must be 0 or greater.'
    }

    const valid = Object.keys(errors).length === 0
    if (!valid) {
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
    const netCashFlow = rev - cost - monthlyPayment

    return {
      valid: true as const,
      errors,
      principal: p,
      monthlyPayment,
      totalRepayment,
      totalInterest,
      revenue: rev,
      cost,
      netCashFlow,
    }
  }, [principal, annualRate, termMonths, monthlyRevenue, monthlyCost])

  const repaymentData = parsed.valid
    ? [
        { name: 'Principal', value: Math.round(parsed.principal), color: 'oklch(0.495 0.135 162)' },
        { name: 'Total Interest', value: Math.round(parsed.totalInterest), color: 'oklch(0.72 0.16 75)' },
      ]
    : []

  const cashFlowData = parsed.valid
    ? [
        { name: 'Revenue', amount: Math.round(parsed.revenue) },
        { name: 'Expenses', amount: Math.round(parsed.cost) },
        { name: 'Installment', amount: Math.round(parsed.monthlyPayment) },
        { name: 'Net Cash Flow', amount: Math.round(parsed.netCashFlow) },
      ]
    : []

  const handleRunScenario = async () => {
    if (!parsed.valid || !profileId) return
    setApiError(null)
    try {
      const accepted = await createAssessment.mutateAsync({
        body: {
          profile_id: profileId,
          scenario: {
            principal_lkr: Math.round(parsed.principal),
            annual_interest_rate_pct: Number(annualRate),
            months: Number(termMonths),
            monthly_revenue_lkr: Math.round(parsed.revenue),
            monthly_cost_lkr: Math.round(parsed.cost),
          },
        },
      })
      setRunId(accepted.run_id)
    } catch (err) {
      setApiError(err instanceof Error ? err.message : 'Failed to submit financial scenario.')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">
              Financial Analysis
            </h2>
            <Badge variant="outline" className="text-xs">
              {dataSourceMode === 'api' && assessment.data?.financial_scenarios.length
                ? 'Backend Scenario'
                : 'Illustrative Estimate'}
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
          <strong className="text-foreground">Illustrative Scenario:</strong> Calculations use
          standard fixed-rate amortization and are not a binding credit offer.
        </span>
      </div>

      {/* Scenario Inputs */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Scenario Inputs</CardTitle>
          <CardDescription>
            Adjust loan terms and operating figures to model repayment capacity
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
                max={360}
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

      {/* Summary KPIs */}
      {parsed.valid && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Est. Monthly Installment</CardDescription>
                <CardTitle className="text-xl tabular-nums">
                  {formatLkr(parsed.monthlyPayment)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Interest</CardDescription>
                <CardTitle className="text-xl tabular-nums">
                  {formatLkr(parsed.totalInterest)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Repayment</CardDescription>
                <CardTitle className="text-xl tabular-nums">
                  {formatLkr(parsed.totalRepayment)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Projected Net Cash Flow</CardDescription>
                <CardTitle
                  className={`text-xl tabular-nums ${
                    parsed.netCashFlow < 0 ? 'text-destructive' : 'text-foreground'
                  }`}
                >
                  {formatLkr(parsed.netCashFlow)}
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
