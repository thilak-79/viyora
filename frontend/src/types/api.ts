import type { BusinessStage } from '@/types/profile'

export type RunState = 'queued' | 'running' | 'completed' | 'partial' | 'failed'

export interface HealthResponse {
  status: string
  database: string
  data_mode?: 'demo' | 'live'
  llm_planner_configured?: boolean
}

export interface ProfilePatch {
  business_name?: string | null
  sector?: string | null
  idea?: string | null
  district?: string | null
  business_stage?: BusinessStage | null
  registered?: boolean | null
  capital_lkr?: number | null
  loan_request_lkr?: number | null
  monthly_revenue_lkr?: number | null
  monthly_cost_lkr?: number | null
  years_operating?: number | null
  documents?: string[] | null
}

export interface Evidence {
  evidence_id: string
  source_id: string
  source_url: string
  page: number | null
  quote: string
  retrieved_at: string
  section: string | null
}

export interface Rule {
  rule_id: string
  field: string
  operator: 'eq' | 'gte' | 'lte' | 'in' | 'contains' | 'document_present' | 'review_required'
  expected: unknown
  mandatory: boolean
  evidence_ids: string[]
}

export interface Opportunity {
  opportunity_id: string
  type: 'loan' | 'tender'
  title: string
  provider: string
  state: 'active' | 'closed' | 'unknown'
  deadline_at: string | null
  rules: Rule[]
  evidence: Evidence[]
  is_demo: boolean
}

export interface RuleCheck {
  rule_id: string
  status: 'pass' | 'fail' | 'unknown' | 'review_required'
  reason: string
  evidence_ids: string[]
  actual: unknown
  expected: unknown
}

export interface EligibilityResult {
  opportunity_id: string
  status: 'potentially_eligible' | 'potentially_ineligible' | 'insufficient_information' | 'closed'
  checks: RuleCheck[]
  missing_documents: string[]
  warnings: string[]
}

export interface FinanceInput {
  principal_lkr: number
  annual_interest_rate_pct: number
  months: number
  monthly_revenue_lkr?: number | null
  monthly_cost_lkr?: number | null
}

export interface FinanceResult {
  assumptions: FinanceInput
  monthly_payment_lkr: string
  total_interest_lkr: string
  monthly_cash_flow_after_payment_lkr: string | null
  disclaimer: string
}

export interface ReadinessStep {
  step_id: string
  action: string
  state: 'completed' | 'missing' | 'needs_review'
  source_url: string | null
  retrieved_at: string | null
}

export interface Competitor {
  name: string
  category: string
  lat: number
  lon: number
  source_url: string
  retrieved_at: string | null
}

export interface AssessmentRequest {
  profile_id: string
  scenario?: FinanceInput | null
}

export interface Accepted {
  run_id: string
  state: RunState
}

export interface AssessmentResponse {
  run_id: string
  profile_id: string
  state: RunState
  data_mode: 'demo' | 'live'
  results: EligibilityResult[]
  opportunities: Opportunity[]
  financial_scenarios: FinanceResult[]
  readiness: ReadinessStep[]
  competitors: Competitor[]
  warnings: string[]
  trace: string[]
  planner: string | null
  node_timings_ms?: Record<string, number>
  workflow_duration_ms?: number | null
  created_at: string
  updated_at: string
  disclaimer: string
}
