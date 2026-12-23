import { assert, describe, it } from 'vitest'

import {
  currentFinancialResult,
  EMPTY_ADVANCED_INPUTS,
  estimateMockLoan,
  financialRequestKey,
  parseFinancialInputs,
  summarizeBackendLoan,
} from '../lib/financial-scenario'
import type { FinancialInputs } from '../lib/financial-scenario'
import type { AdvancedFinanceResponse } from '../types/api'

const basic: FinancialInputs = {
  principal: '120000',
  annualRate: '0',
  termMonths: '12',
  monthlyRevenue: '80000',
  monthlyCost: '45000',
  ...EMPTY_ADVANCED_INPUTS,
}

const full: FinancialInputs = {
  ...basic,
  existingDebt: '5000',
  fixedCost: '30000',
  sellingPrice: '150',
  variableCost: '90',
  startupCost: '200000',
  reserveMonths: '3',
  availableCapital: '150000',
  openingCash: '150000',
  projectionMonths: '13',
}

function exampleResult(): AdvancedFinanceResponse {
  const { request, scenario } = parseFinancialInputs(full, true)
  if (!request || !scenario) throw new Error('Expected valid financial inputs')
  return {
    assumptions: request,
    loan: {
      assumptions: scenario,
      monthly_payment_lkr: '10000.00',
      total_interest_lkr: '0.00',
      monthly_cash_flow_after_payment_lkr: '25000.00',
      disclaimer: 'Illustrative',
    },
    break_even_units: 500,
    affordability: {
      operating_cash_lkr: '35000.00',
      total_debt_payment_lkr: '15000.00',
      remaining_cash_lkr: '20000.00',
      coverage_ratio: '2.33',
    },
    capital_requirement: null,
    cash_flow_projection: [],
    warnings: [],
    disclaimer: 'Illustrative',
  }
}

describe('Financial scenario input and response handling', () => {
  it('builds the verified complete backend request', () => {
    const { request, errors } = parseFinancialInputs(full, true)
    assert.deepEqual(errors, {})
    assert.deepEqual(request, {
      scenario: {
        principal_lkr: 120000, annual_interest_rate_pct: 0, months: 12,
        monthly_revenue_lkr: 80000, monthly_cost_lkr: 45000,
      },
      existing_debt_payment_lkr: 5000,
      break_even: { monthly_fixed_cost_lkr: 30000, unit_selling_price_lkr: 150, unit_variable_cost_lkr: 90 },
      capital: { startup_cost_lkr: 200000, reserve_months: 3, available_capital_lkr: 150000 },
      projection: { opening_cash_lkr: 150000, months: 13 },
    })
  })

  it('preserves blank amounts as unknown and explicit zero as known', () => {
    const { request } = parseFinancialInputs({
      ...basic, monthlyRevenue: '', monthlyCost: '0', existingDebt: '0',
    }, true)
    if (!request) throw new Error('Expected a valid financial request')
    assert.strictEqual(request.scenario.monthly_revenue_lkr, null)
    assert.strictEqual(request.scenario.monthly_cost_lkr, 0)
    assert.strictEqual(request.existing_debt_payment_lkr, 0)
    assert.strictEqual(request.break_even, null)
    assert.strictEqual(request.capital, null)
    assert.strictEqual(request.projection, null)
  })

  it('does not treat an empty interest rate as zero', () => {
    const output = parseFinancialInputs({ ...basic, annualRate: '' }, true)
    assert.strictEqual(output.scenario, null)
    assert.strictEqual(output.request, null)
    assert.ok(output.errors.annualRate)
  })

  it('rejects fractional whole-rupee amounts and invalid loan bounds', () => {
    for (const fields of [
      { ...basic, principal: '120000.25' },
      { ...basic, termMonths: '601' },
      { ...basic, monthlyCost: '-1' },
      { ...basic, monthlyRevenue: '1000000000001' },
      { ...basic, annualRate: '101' },
    ]) {
      assert.strictEqual(parseFinancialInputs(fields, true).scenario, null)
    }
  })

  it('requires either all or none of each optional group', () => {
    const output = parseFinancialInputs({ ...basic, fixedCost: '1000', projectionMonths: '12' }, true)
    if (!output.scenario) throw new Error('Expected a valid scenario')
    assert.strictEqual(output.request, null)
    assert.ok(output.errors.sellingPrice)
    assert.ok(output.errors.variableCost)
    assert.ok(output.errors.openingCash)
  })

  it('accepts legitimate zero reserve and rejects invalid projection duration', () => {
    assert.ok(parseFinancialInputs({ ...full, reserveMonths: '0' }, true).request)
    assert.strictEqual(parseFinancialInputs({ ...full, projectionMonths: '0' }, true).request, null)
    assert.strictEqual(parseFinancialInputs({ ...full, reserveMonths: '121' }, true).request, null)
  })

  it('continues basic local estimates without requiring advanced inputs', () => {
    const output = parseFinancialInputs({ ...basic, fixedCost: '1000' }, false)
    if (!output.scenario) throw new Error('Expected a valid scenario')
    assert.strictEqual(estimateMockLoan(output.scenario).payment, 10000)
  })

  it('does not display completed results for changed or invalid inputs', () => {
    const request = parseFinancialInputs(full, true).request
    const key = financialRequestKey(request)
    if (key === null) throw new Error('Expected a valid request key')
    const data = exampleResult()
    const completed = { key, data }
    assert.strictEqual(currentFinancialResult(key, completed), data)
    const changed = parseFinancialInputs({ ...full, existingDebt: '0' }, true).request
    assert.strictEqual(currentFinancialResult(financialRequestKey(changed), completed), null)
    assert.strictEqual(currentFinancialResult(null, completed), null)
  })

  it('uses backend values rather than recomputing the loan locally', () => {
    const data = exampleResult()
    data.loan.monthly_payment_lkr = '10001.23'
    data.loan.monthly_cash_flow_after_payment_lkr = null
    const summary = summarizeBackendLoan(data)
    assert.strictEqual(summary.payment, 10001.23)
    assert.strictEqual(summary.remaining, null)
  })

  it('keeps absent operating costs unavailable in mock estimates', () => {
    const output = parseFinancialInputs({ ...basic, monthlyCost: '' }, false)
    if (!output.scenario) throw new Error('Expected a valid scenario')
    assert.strictEqual(estimateMockLoan(output.scenario).remaining, null)
  })
})
