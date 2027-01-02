import '@testing-library/jest-dom/vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { OpportunityDiscoveryView } from '@/components/OpportunityDiscoveryView'
import { ProfileProvider } from '@/context/ProfileContext'
import { apiClient, getOrCreateSessionId } from '@/lib/api'
import { formatDocumentLabel, formatEligibilityStatus, formatOpportunityState } from '@/lib/labels'
import { CompetitorAnalysisPage } from '@/pages/CompetitorAnalysisPage'
import { EligibilityAssessmentPage } from '@/pages/EligibilityAssessmentPage'
import { FinancingDiscoveryPage } from '@/pages/FinancingDiscoveryPage'
import { FinancialAnalysisPage } from '@/pages/FinancialAnalysisPage'
import { ReportsPage } from '@/pages/ReportsPage'
import { RoadmapPage } from '@/pages/RoadmapPage'
import { EMPTY_PROFILE_INPUT } from '@/types/profile'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

// Session-mode tests must not depend on the developer's local Vite configuration.
vi.mock('@/lib/supabase', () => ({ AUTH_MODE: 'local', supabase: null }))

function renderWithProviders(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <ProfileProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </ProfileProvider>
    </QueryClientProvider>,
  )
}

describe('Viyora Frontend Core', () => {
  it('generates and persists a UUIDv4 session token', () => {
    const id1 = getOrCreateSessionId()
    const id2 = getOrCreateSessionId()
    expect(id1).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i)
    expect(id2).toBe(id1)
  })

  it('attaches X-Viyora-Session to protected API requests', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'ok', database: 'ready' }),
    })
    vi.stubGlobal('fetch', fetchMock)

    await apiClient.getHealth()
    const healthHeaders = fetchMock.mock.calls[0][1]?.headers as Record<string, string>
    expect(healthHeaders['X-Viyora-Session']).toBeUndefined()

    await apiClient.getProfile('00000000-0000-4000-8000-000000000001')
    const profileHeaders = fetchMock.mock.calls[1][1]?.headers as Record<string, string>
    expect(profileHeaders['X-Viyora-Session']).toBe(getOrCreateSessionId())
  })

  it('preserves unknown profile fields as null', () => {
    expect(EMPTY_PROFILE_INPUT.business_name).toBeNull()
    expect(EMPTY_PROFILE_INPUT.district).toBeNull()
    expect(EMPTY_PROFILE_INPUT.registered).toBeNull()
    expect(EMPTY_PROFILE_INPUT.capital_lkr).toBeNull()
    expect(EMPTY_PROFILE_INPUT.documents).toBeNull()
  })

  it('formats enum values and canonical document IDs into human-friendly labels', () => {
    expect(formatEligibilityStatus('potentially_eligible')).toBe('Potentially Eligible')
    expect(formatEligibilityStatus('insufficient_information')).toBe('Needs More Info')
    expect(formatOpportunityState('unknown')).toBe('Status Unconfirmed')
    expect(formatDocumentLabel('business_registration')).toBe('Business Registration (BR)')
    expect(formatDocumentLabel('business_plan')).toBe('Business Plan')
    expect(formatDocumentLabel('supplier_registration')).toBe('Supplier Registration')
  })

  it('renders queued, partial, and failed assessment states with retry', () => {
    const onRetry = vi.fn()
    const { rerender } = render(
      <AssessmentStateNotice
        runId="12345678-1234-4123-8123-123456789012"
        isLoading={false}
        isError={false}
        error={null}
        data={{
          run_id: '12345678-1234-4123-8123-123456789012',
          profile_id: 'p1',
          state: 'queued',
          data_mode: 'demo',
          results: [],
          opportunities: [],
          financial_scenarios: [],
          readiness: [],
          competitors: [],
          warnings: [],
          trace: [],
          planner: null,
          created_at: '2026-12-22T00:00:00Z',
          updated_at: '2026-12-22T00:00:00Z',
          disclaimer: 'Preliminary',
        }}
        onRetry={onRetry}
      />,
    )
    expect(screen.getByText(/Polling for results/i)).toBeInTheDocument()

    rerender(
      <AssessmentStateNotice
        runId="12345678-1234-4123-8123-123456789012"
        isLoading={false}
        isError={true}
        error={new Error('Network error')}
        data={undefined}
        onRetry={onRetry}
      />,
    )
    expect(screen.getByText('Network error')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Retry/i }))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })

  it('does not fall back to mock data in API mode when no runId exists', () => {
    renderWithProviders(<FinancingDiscoveryPage />)
    expect(screen.getByText(/No active assessment yet/i)).toBeInTheDocument()

    cleanup()
    renderWithProviders(<ReportsPage />)
    expect(screen.getByText(/No active assessment report/i)).toBeInTheDocument()
  })

  it('restores saved profile from apiClient.getProfile on startup', async () => {
    window.localStorage.setItem('viyora_profile_id', '00000000-0000-4000-8000-000000000099')
    const getProfileSpy = vi.spyOn(apiClient, 'getProfile').mockResolvedValue({
      profile_id: '00000000-0000-4000-8000-000000000099',
      business_name: 'Restored Agro',
      sector: 'Agriculture & Agribusiness',
      idea: 'Spice exports',
      district: 'Kandy',
      business_stage: 'operating',
      registered: true,
      capital_lkr: null,
      loan_request_lkr: null,
      monthly_revenue_lkr: null,
      monthly_cost_lkr: null,
      years_operating: null,
      documents: null,
    })

    renderWithProviders(<FinancingDiscoveryPage />)
    await waitFor(() => {
      expect(getProfileSpy).toHaveBeenCalledWith('00000000-0000-4000-8000-000000000099')
    })
    window.localStorage.removeItem('viyora_profile_id')
  })

  it('rejects blank required inputs and supports 600-month terms in FinancialAnalysisPage', () => {
    renderWithProviders(<FinancialAnalysisPage />)
    const termInput = screen.getByLabelText(/Repayment \(Months\)/i)
    fireEvent.change(termInput, { target: { value: '600' } })
    expect(termInput).toHaveAttribute('aria-invalid', 'false')
    fireEvent.change(termInput, { target: { value: '601' } })
    expect(termInput).toHaveAttribute('aria-invalid', 'true')

    const loanInput = screen.getByLabelText(/Loan Amount \(LKR\)/i)
    fireEvent.change(loanInput, { target: { value: '' } })
    expect(loanInput).toHaveAttribute('aria-invalid', 'true')
    expect(loanInput).toHaveAccessibleDescription('Enter a value.')
  })

  it('shows empty state in EligibilityAssessmentPage when no runId exists in API mode', () => {
    renderWithProviders(<EligibilityAssessmentPage />)
    expect(screen.getByText(/No active assessment yet/i)).toBeInTheDocument()
  })

  it('shows accurate data-source badges in CompetitorAnalysisPage without claiming Live Data prematurely', async () => {
    window.localStorage.setItem('viyora_run_id', '00000000-0000-4000-8000-000000000077')
    vi.spyOn(apiClient, 'getAssessment').mockResolvedValue({
      run_id: '00000000-0000-4000-8000-000000000077',
      profile_id: 'p1',
      state: 'completed',
      data_mode: 'demo',
      results: [],
      opportunities: [],
      financial_scenarios: [],
      readiness: [],
      competitors: [],
      warnings: [],
      trace: [],
      planner: null,
      created_at: '2026-12-22T00:00:00Z',
      updated_at: '2026-12-22T00:00:00Z',
      disclaimer: 'Preliminary',
    })

    renderWithProviders(<CompetitorAnalysisPage />)
    expect(await screen.findByText('Demo Data')).toBeInTheDocument()
    expect(screen.queryByText('Live Data')).not.toBeInTheDocument()
    expect(screen.queryByText('Live Assessment')).not.toBeInTheDocument()
    window.localStorage.removeItem('viyora_run_id')
  })

  it('displays Not available for missing opportunity fields and preserves zero amounts', () => {
    renderWithProviders(
      <OpportunityDiscoveryView
        title="Financing Discovery"
        description="Test opportunities"
        opportunities={[
          {
            opportunity_id: 'opp-null-amt',
            type: 'loan',
            title: 'Null Amount Opportunity',
            provider: 'Provider A',
            state: 'active',
            deadline_at: '2028-01-01T00:00:00Z',
            amount_lkr: null,
            match_reason: 'Test',
            eligibility_status: 'potentially_eligible',
            is_demo: true,
            evidence: [],
            requirements: [],
          },
          {
            opportunity_id: 'opp-zero-amt',
            type: 'loan',
            title: 'Zero Amount Opportunity',
            provider: 'Provider B',
            state: 'active',
            deadline_at: '2028-01-01T00:00:00Z',
            amount_lkr: 0,
            match_reason: 'Test',
            eligibility_status: 'potentially_eligible',
            is_demo: true,
            evidence: [],
            requirements: [],
          },
        ]}
      />,
    )

    const nullCard = screen.getByText('Null Amount Opportunity').closest('[data-slot="card"]') as HTMLElement
    expect(within(nullCard).getByText('Not available')).toBeInTheDocument()

    const zeroCard = screen.getByText('Zero Amount Opportunity').closest('[data-slot="card"]') as HTMLElement
    expect(within(zeroCard).getByText('LKR 0')).toBeInTheDocument()
  })

  it('renders readable document labels in RoadmapPage for supplier_registration', async () => {
    window.localStorage.setItem('viyora_run_id', '00000000-0000-4000-8000-000000000088')
    vi.spyOn(apiClient, 'getAssessment').mockResolvedValue({
      run_id: '00000000-0000-4000-8000-000000000088',
      profile_id: 'p1',
      state: 'completed',
      data_mode: 'demo',
      results: [
        {
          opportunity_id: 'tnd-1',
          status: 'insufficient_information',
          checks: [],
          missing_documents: ['supplier_registration'],
          warnings: [],
        },
      ],
      opportunities: [],
      financial_scenarios: [],
      readiness: [],
      competitors: [],
      warnings: [],
      trace: [],
      planner: null,
      created_at: '2026-12-22T00:00:00Z',
      updated_at: '2026-12-22T00:00:00Z',
      disclaimer: 'Preliminary',
    })

    renderWithProviders(<RoadmapPage />)
    expect(await screen.findByText('Provide Supplier Registration')).toBeInTheDocument()
    expect(screen.queryByText('Provide supplier_registration')).not.toBeInTheDocument()
    window.localStorage.removeItem('viyora_run_id')
  })
})
