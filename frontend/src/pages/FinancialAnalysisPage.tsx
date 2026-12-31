import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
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
import { apiClient } from '@/lib/api'
import {
  currentFinancialResult,
  EMPTY_ADVANCED_INPUTS,
  estimateMockLoan,
  financialRequestKey,
  parseFinancialInputs,
  summarizeBackendLoan,
} from '@/lib/financial-scenario'
import type { FinanceField, FinancialInputs, LoanSummary } from '@/lib/financial-scenario'
import type { AdvancedFinanceResponse } from '@/types/api'

const GREEN = 'oklch(0.495 0.135 162)'
const GOLD = 'oklch(0.72 0.16 75)'

function formatLkr(value: number | string | null): string {
  if (value === null || !Number.isFinite(Number(value))) return 'Unavailable'
  return `LKR ${Number(value).toLocaleString('en-LK', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

function fromProfile(value: number | null | undefined): string {
  return value == null ? '' : String(value)
}

interface NumericFieldProps {
  name: FinanceField
  label: string
  value: string
  onChange: (name: FinanceField, value: string) => void
  error?: string
  min?: number
  max?: number
  step?: number | 'any'
  placeholder?: string
}

function NumericField({ name, label, value, onChange, error, min = 0, max = 1e12, step = 1, placeholder }: NumericFieldProps) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={name}>{label}</Label>
      <Input
        id={name}
        type="number"
        min={min}
        max={max}
        step={step}
        value={value}
        placeholder={placeholder}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${name}-error` : undefined}
        onChange={(e) => onChange(name, e.target.value)}
      />
      {error && <p id={`${name}-error`} className="text-xs text-destructive">{error}</p>}
    </div>
  )
}

function Metric({ label, value, negative = false }: { label: string; value: string; negative?: boolean }) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardDescription>{label}</CardDescription>
        <CardTitle className={`text-xl tabular-nums break-words ${negative ? 'text-destructive' : 'text-foreground'}`}>
          {value}
        </CardTitle>
      </CardHeader>
    </Card>
  )
}

function LoanOverview({ summary }: { summary: LoanSummary }) {
  const repaymentData = [
    { name: 'Principal', value: summary.principal, color: GREEN },
    { name: 'Total Interest', value: summary.interest, color: GOLD },
  ]
  const cashFlowData = [
    { name: 'Revenue', amount: summary.revenue },
    { name: 'Expenses', amount: summary.cost },
    { name: 'Installment', amount: summary.payment },
    { name: 'After loan', amount: summary.remaining },
  ].filter((item) => item.amount !== null)

  return (
    <>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Metric label="Est. Monthly Installment" value={formatLkr(summary.payment)} />
        <Metric label="Total Interest" value={formatLkr(summary.interest)} />
        <Metric label="Total Repayment" value={formatLkr(summary.principal + summary.interest)} />
        <Metric
          label="Monthly Cash After New Loan"
          value={formatLkr(summary.remaining)}
          negative={summary.remaining !== null && summary.remaining < 0}
        />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle className="text-base">Repayment Breakdown</CardTitle>
            <CardDescription>Principal and total interest over the loan term</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={repaymentData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={55} outerRadius={85}>
                  {repaymentData.map((entry) => <Cell key={entry.name} fill={entry.color} />)}
                </Pie>
                <Tooltip formatter={(val) => formatLkr(Number(val))} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle className="text-base">Monthly Cash Flow</CardTitle>
            <CardDescription>Before existing debt payments. Unknown amounts are omitted.</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cashFlowData}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${Number(v) / 1000}k`} />
                <Tooltip formatter={(val) => formatLkr(Number(val))} />
                <Bar dataKey="amount" fill={GREEN} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>
    </>
  )
}

function AdvancedResults({ result }: { result: AdvancedFinanceResponse }) {
  const affordability = result.affordability
  const capital = result.capital_requirement
  const projection = result.cash_flow_projection.map((point) => ({
    month: point.month,
    balance: Number(point.closing_cash_lkr),
  }))
  // Include the explicitly entered opening balance, not a fabricated month zero.
  if (projection.length && result.assumptions.projection) {
    projection.unshift({ month: 0, balance: result.assumptions.projection.opening_cash_lkr })
  }

  return (
    <section className="space-y-4" aria-label="Advanced financial results">
      <h3 className="text-lg font-semibold">Advanced Financial Results</h3>
      {result.warnings.length > 0 && (
        <div role="status" className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4 text-sm space-y-1">
          <p className="font-medium">Calculation notes</p>
          <ul className="list-disc pl-5">
            {result.warnings.map((warning) => <li key={warning}>{warning}</li>)}
          </ul>
        </div>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Break-even Analysis</CardTitle>
            <CardDescription>Units needed per month to cover the specified fixed costs</CardDescription>
          </CardHeader>
          <CardContent>
            {result.break_even_units !== null ? (
              <p className="text-2xl font-semibold tabular-nums">{result.break_even_units.toLocaleString()} units/month</p>
            ) : (
              <p className="text-sm text-muted-foreground">
                {result.assumptions.break_even ? 'Break-even unavailable for these assumptions.' : 'No break-even inputs supplied.'}
              </p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Affordability</CardTitle>
            <CardDescription>Illustrative debt coverage, not an approval decision</CardDescription>
          </CardHeader>
          <CardContent>
            {affordability ? (
              <dl className="grid grid-cols-2 gap-4 text-sm">
                <div><dt className="text-muted-foreground">Operating cash</dt><dd className="font-medium">{formatLkr(affordability.operating_cash_lkr)}</dd></div>
                <div><dt className="text-muted-foreground">Total monthly debt</dt><dd className="font-medium">{formatLkr(affordability.total_debt_payment_lkr)}</dd></div>
                <div><dt className="text-muted-foreground">Cash after all debt</dt><dd className={`font-medium ${Number(affordability.remaining_cash_lkr) < 0 ? 'text-destructive' : ''}`}>{formatLkr(affordability.remaining_cash_lkr)}</dd></div>
                <div><dt className="text-muted-foreground">Debt coverage ratio</dt><dd className="font-medium">{affordability.coverage_ratio === null ? 'Unavailable' : `${affordability.coverage_ratio}×`}</dd></div>
              </dl>
            ) : (
              <p className="text-sm text-muted-foreground">Not assessed. Provide revenue, expenses and existing monthly debt (zero if none).</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Capital Requirement</CardTitle>
          <CardDescription>Startup costs and operating reserve compared with available capital</CardDescription>
        </CardHeader>
        <CardContent>
          {capital ? (
            <dl className="grid grid-cols-2 lg:grid-cols-5 gap-4 text-sm">
              {[
                ['Startup costs', capital.startup_cost_lkr],
                ['Operating reserve', capital.operating_reserve_lkr],
                ['Total required', capital.total_required_lkr],
                ['Available capital', capital.available_capital_lkr],
                ['Funding gap', capital.funding_gap_lkr],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt className="text-muted-foreground">{label}</dt>
                  <dd className="font-semibold tabular-nums break-words">{formatLkr(value)}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="text-sm text-muted-foreground">Not assessed. Supply capital inputs and monthly operating expenses.</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Multi-month Cash Flow Projection</CardTitle>
          <CardDescription>
            Closing cash balance including existing debt. The new loan payment ends after its repayment period.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {projection.length > 0 ? (
            <>
              <div className="h-72 min-w-0">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={projection}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} tickFormatter={(v) => `M${v}`} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${Number(v) / 1000}k`} />
                    <Tooltip labelFormatter={(v) => `Month ${v}`} formatter={(v) => formatLkr(Number(v))} />
                    <Line type="linear" dataKey="balance" name="Closing cash" stroke={GREEN} strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-3 text-sm">Final projected balance: <strong>{formatLkr(projection[projection.length - 1]?.balance ?? null)}</strong></p>
              <details className="mt-3 text-sm">
                <summary className="cursor-pointer text-primary font-medium">View monthly balances</summary>
                <div className="mt-2 max-h-64 overflow-auto rounded-md border">
                  <table className="w-full text-sm">
                    <thead><tr className="border-b"><th className="p-2 text-left">Month</th><th className="p-2 text-right">Closing cash</th></tr></thead>
                    <tbody>
                      {projection.map((point) => (
                        <tr key={point.month} className="border-b last:border-0">
                          <td className="p-2">{point.month}</td>
                          <td className={`p-2 text-right tabular-nums ${point.balance < 0 ? 'text-destructive' : ''}`}>{formatLkr(point.balance)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">Not assessed. Supply the projection inputs, revenue, expenses and existing monthly debt.</p>
          )}
        </CardContent>
      </Card>
      <p className="text-xs text-muted-foreground">{result.disclaimer}</p>
    </section>
  )
}

export function FinancialAnalysisPage() {
  const { profile, profileId, runId, dataSourceMode, setRunId } = useProfile()
  const isApi = dataSourceMode === 'api'
  const assessment = useAssessmentQuery(isApi ? runId : null)
  const createAssessment = useCreateAssessmentMutation()

  const [inputs, setInputs] = useState<FinancialInputs>(() => ({
    principal: fromProfile(profile?.loan_request_lkr),
    annualRate: isApi ? '' : '14.5',
    termMonths: isApi ? '' : '36',
    monthlyRevenue: fromProfile(profile?.monthly_revenue_lkr),
    monthlyCost: fromProfile(profile?.monthly_cost_lkr),
    ...EMPTY_ADVANCED_INPUTS,
  }))
  const [completed, setCompleted] = useState<{ key: string; data: AdvancedFinanceResponse } | null>(null)
  const [calculating, setCalculating] = useState(false)
  const [calculationError, setCalculationError] = useState<{ key: string; message: string } | null>(null)
  const [assessmentError, setAssessmentError] = useState<string | null>(null)

  const { scenario, request, errors } = parseFinancialInputs(inputs, isApi)
  const key = isApi ? financialRequestKey(request) : null
  const result = isApi ? currentFinancialResult(key, completed) : null
  const summary = isApi
    ? result ? summarizeBackendLoan(result) : null
    : scenario ? estimateMockLoan(scenario) : null

  const setField = (name: FinanceField, value: string) => {
    setInputs((previous) => ({ ...previous, [name]: value }))
  }
  const field = (name: FinanceField, label: string, options: Partial<Omit<NumericFieldProps, 'name' | 'label' | 'value' | 'onChange' | 'error'>> = {}) => (
    <NumericField key={name} name={name} label={label} value={inputs[name]} error={errors[name]} onChange={setField} {...options} />
  )

  const loadExample = () => setInputs({
    principal: '120000',
    annualRate: '0',
    termMonths: '12',
    monthlyRevenue: '80000',
    monthlyCost: '45000',
    existingDebt: '5000',
    fixedCost: '30000',
    sellingPrice: '150',
    variableCost: '90',
    startupCost: '200000',
    reserveMonths: '3',
    availableCapital: '150000',
    openingCash: '150000',
    projectionMonths: '13',
  })

  const handleCalculate = async () => {
    if (!isApi || !request || key === null || calculating) return
    setCalculationError(null)
    setCompleted(null)
    setCalculating(true)
    try {
      const data = await apiClient.calculateFinancialAnalysis(request)
      setCompleted({ key, data })
    } catch (err) {
      setCalculationError({ key, message: err instanceof Error ? err.message : 'Financial calculation failed.' })
    } finally {
      setCalculating(false)
    }
  }

  const handleSaveScenario = async () => {
    if (!request || !profileId || createAssessment.isPending) return
    setAssessmentError(null)
    try {
      const accepted = await createAssessment.mutateAsync({
        body: { profile_id: profileId, scenario: request.scenario, advanced_finance: request },
      })
      setRunId(accepted.run_id)
    } catch (err) {
      setAssessmentError(err instanceof Error ? err.message : 'Failed to submit financial scenario.')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">Financial Analysis</h2>
            <Badge variant="outline" className="text-xs">
              {isApi ? result ? 'Backend calculation' : 'Backend mode' : 'Illustrative local estimate'}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">Model loan repayment, affordability and business cash flow in LKR.</p>
        </div>
        <Button size="sm" variant="outline" onClick={loadExample}>Load illustrative example</Button>
      </div>

      {isApi && (
        <AssessmentStateNotice
          runId={runId}
          isLoading={assessment.isLoading}
          isError={assessment.isError}
          error={assessment.error}
          data={assessment.data}
          onRetry={() => assessment.refetch()}
        />
      )}
      <div className="rounded-lg border border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground flex items-start gap-2.5">
        <Info className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <span>Illustrative fixed-rate calculations only, not a loan offer or approval. Use operating expenses excluding debt repayments. Leave unknown optional values blank; enter zero only when the amount is known to be zero.</span>
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <CardTitle className="text-base">Scenario Inputs</CardTitle>
              <CardDescription>Loan terms and monthly operating figures</CardDescription>
            </div>
            {profile && (
              <Button size="sm" variant="outline" onClick={() => setInputs((previous) => ({
                ...previous,
                principal: fromProfile(profile.loan_request_lkr),
                monthlyRevenue: fromProfile(profile.monthly_revenue_lkr),
                monthlyCost: fromProfile(profile.monthly_cost_lkr),
              }))}>Use profile amounts</Button>
            )}
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {field('principal', 'Loan Amount (LKR)', { min: 1 })}
          {field('annualRate', 'Annual Interest (%)', { max: 100, step: 'any' })}
          {field('termMonths', 'Repayment (Months)', { min: 1, max: 600 })}
          {field('monthlyRevenue', 'Monthly Revenue (LKR)', { placeholder: 'Unknown' })}
          {field('monthlyCost', 'Monthly Operating Expenses (LKR)', { placeholder: 'Unknown' })}
          {isApi && field('existingDebt', 'Existing Monthly Debt Payments (LKR)', { placeholder: '0 if none' })}
        </CardContent>
      </Card>

      {isApi && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Break-even Inputs</CardTitle>
                <CardDescription>Optional: complete all three fields or leave all blank.</CardDescription>
              </CardHeader>
              <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {field('fixedCost', 'Monthly Fixed Costs (LKR)')}
                {field('sellingPrice', 'Unit Selling Price (LKR)')}
                {field('variableCost', 'Unit Variable Cost (LKR)')}
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Capital Inputs</CardTitle>
                <CardDescription>Optional: complete all three fields or leave all blank.</CardDescription>
              </CardHeader>
              <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {field('startupCost', 'Startup Costs (LKR)')}
                {field('reserveMonths', 'Operating Reserve (Months)', { max: 120 })}
                {field('availableCapital', 'Available Capital (LKR)', {
                  placeholder: 'Enter available capital',
                })}
              </CardContent>
            </Card>
          </div>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Cash Projection Inputs</CardTitle>
              <CardDescription>Optional: enter both the opening balance and projection duration.</CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {field('openingCash', 'Opening Cash Balance (LKR)')}
              {field('projectionMonths', 'Projection Duration (Months)', { min: 1, max: 120 })}
            </CardContent>
          </Card>

          <div className="flex flex-wrap gap-2 items-center">
            <Button disabled={!request || calculating} onClick={handleCalculate}>
              <Play className="h-4 w-4 mr-1.5" />
              {calculating ? 'Calculating...' : 'Calculate Financial Analysis'}
            </Button>
            <Button variant="outline" disabled={!request || !profileId || createAssessment.isPending} onClick={handleSaveScenario}>
              {createAssessment.isPending ? 'Submitting...' : 'Run Backend Scenario for Report'}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            Calculate uses the current inputs without creating an assessment. Run Backend Scenario saves the current basic and advanced financial inputs to a new assessment. The server calculates and saves the report results.
          </p>
          {calculationError && calculationError.key === key && (
            <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{calculationError.message}</div>
          )}
          {assessmentError && (
            <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{assessmentError}</div>
          )}
        </>
      )}

      {summary && <LoanOverview summary={summary} />}
      {result && <AdvancedResults result={result} />}
      {isApi && !result && (
        <Card>
          <CardContent className="py-6 text-sm text-muted-foreground" role="status">
            {calculating ? 'Calculating financial results...' : completed ? 'Inputs changed. Calculate again to view updated results.' : 'Enter your scenario and select Calculate Financial Analysis to view backend results.'}
          </CardContent>
        </Card>
      )}
      {!isApi && (
        <p className="text-xs text-muted-foreground">Offline preview: advanced financial analysis requires the backend.</p>
      )}
    </div>
  )
}
