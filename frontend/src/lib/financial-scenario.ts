import type { AdvancedFinanceRequest, AdvancedFinanceResponse, FinanceInput } from '@/types/api'

export interface FinancialInputs {
  principal: string
  annualRate: string
  termMonths: string
  monthlyRevenue: string
  monthlyCost: string
  existingDebt: string
  fixedCost: string
  sellingPrice: string
  variableCost: string
  startupCost: string
  reserveMonths: string
  availableCapital: string
  openingCash: string
  projectionMonths: string
}

export type FinanceField = keyof FinancialInputs
type FieldErrors = Partial<Record<FinanceField, string>>

export const EMPTY_ADVANCED_INPUTS = {
  existingDebt: '',
  fixedCost: '',
  sellingPrice: '',
  variableCost: '',
  startupCost: '',
  reserveMonths: '',
  availableCapital: '',
  openingCash: '',
  projectionMonths: '',
}

export function parseFinancialInputs(fields: FinancialInputs, includeAdvanced: boolean) {
  const errors: FieldErrors = {}
  const read = (key: FinanceField, min: number, max: number, integer: boolean, required = true) => {
    const raw = fields[key].trim()
    if (!raw) {
      if (required) errors[key] = 'Enter a value.'
      return null
    }
    const value = Number(raw)
    if (!Number.isFinite(value) || value < min || value > max || (integer && !Number.isInteger(value))) {
      errors[key] = `Enter ${integer ? 'a whole number' : 'a number'} between ${min.toLocaleString()} and ${max.toLocaleString()}.`
      return null
    }
    return value
  }
  const money = (key: FinanceField, required = true, min = 0) =>
    read(key, min, 1e12, true, required)
  const anyEntered = (...keys: FinanceField[]) => keys.some((key) => fields[key].trim() !== '')

  const principal = money('principal', true, 1)
  const annualRate = read('annualRate', 0, 100, false)
  const months = read('termMonths', 1, 600, true)
  const revenue = money('monthlyRevenue', false)
  const cost = money('monthlyCost', false)

  const scenario: FinanceInput | null = (
    !Object.keys(errors).length && principal !== null && annualRate !== null && months !== null
      ? {
          principal_lkr: principal,
          annual_interest_rate_pct: annualRate,
          months,
          monthly_revenue_lkr: revenue,
          monthly_cost_lkr: cost,
        }
      : null
  )

  let existingDebt: number | null = null
  let breakEven: AdvancedFinanceRequest['break_even'] = null
  let capital: AdvancedFinanceRequest['capital'] = null
  let projection: AdvancedFinanceRequest['projection'] = null

  if (includeAdvanced) {
    existingDebt = money('existingDebt', false)

    if (anyEntered('fixedCost', 'sellingPrice', 'variableCost')) {
      const fixed = money('fixedCost')
      const selling = money('sellingPrice')
      const variable = money('variableCost')
      if (fixed !== null && selling !== null && variable !== null) {
        breakEven = {
          monthly_fixed_cost_lkr: fixed,
          unit_selling_price_lkr: selling,
          unit_variable_cost_lkr: variable,
        }
      }
    }
    if (anyEntered('startupCost', 'reserveMonths', 'availableCapital')) {
      const startup = money('startupCost')
      const reserve = read('reserveMonths', 0, 120, true)
      const available = money('availableCapital')
      if (startup !== null && reserve !== null && available !== null) {
        capital = {
          startup_cost_lkr: startup,
          reserve_months: reserve,
          available_capital_lkr: available,
        }
      }
    }
    if (anyEntered('openingCash', 'projectionMonths')) {
      const openingCash = money('openingCash')
      const horizon = read('projectionMonths', 1, 120, true)
      if (openingCash !== null && horizon !== null) {
        projection = { opening_cash_lkr: openingCash, months: horizon }
      }
    }
  }

  const request: AdvancedFinanceRequest | null =
    scenario && !Object.keys(errors).length
      ? {
          scenario,
          existing_debt_payment_lkr: existingDebt,
          break_even: breakEven,
          capital,
          projection,
        }
      : null

  return { scenario, request, errors }
}

export function financialRequestKey(request: AdvancedFinanceRequest | null): string | null {
  return request ? JSON.stringify(request) : null
}

export function currentFinancialResult(
  key: string | null,
  completed: { key: string; data: AdvancedFinanceResponse } | null,
): AdvancedFinanceResponse | null {
  return completed && key === completed.key ? completed.data : null
}

export interface LoanSummary {
  principal: number
  payment: number
  interest: number
  revenue: number | null
  cost: number | null
  remaining: number | null
}

// Only used for the offline illustrative preview, not for API-mode outputs.
export function estimateMockLoan(scenario: FinanceInput): LoanSummary {
  const principal = scenario.principal_lkr
  const rate = scenario.annual_interest_rate_pct / 1200
  const payment = rate === 0
    ? principal / scenario.months
    : principal * rate / -Math.expm1(-scenario.months * Math.log1p(rate))
  const revenue = scenario.monthly_revenue_lkr ?? null
  const cost = scenario.monthly_cost_lkr ?? null
  return {
    principal,
    payment,
    interest: Math.max(0, payment * scenario.months - principal),
    revenue,
    cost,
    remaining: revenue === null || cost === null ? null : revenue - cost - payment,
  }
}

export function summarizeBackendLoan(result: AdvancedFinanceResponse): LoanSummary {
  const loan = result.loan
  return {
    principal: loan.assumptions.principal_lkr,
    payment: Number(loan.monthly_payment_lkr),
    interest: Number(loan.total_interest_lkr),
    revenue: loan.assumptions.monthly_revenue_lkr ?? null,
    cost: loan.assumptions.monthly_cost_lkr ?? null,
    remaining: loan.monthly_cash_flow_after_payment_lkr === null
      ? null
      : Number(loan.monthly_cash_flow_after_payment_lkr),
  }
}
