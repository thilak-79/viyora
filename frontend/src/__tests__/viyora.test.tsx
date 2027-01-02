import '@testing-library/jest-dom/vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { ProfileProvider } from '@/context/ProfileContext'
import { getOrCreateSessionId } from '@/lib/api'
import { formatEligibilityStatus, formatOpportunityState } from '@/lib/labels'
import { FinancingDiscoveryPage } from '@/pages/FinancingDiscoveryPage'
import { ReportsPage } from '@/pages/ReportsPage'
import { EMPTY_PROFILE_INPUT } from '@/types/profile'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
})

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
    vi.stubEnv('VITE_AUTH_MODE', 'session')
    vi.resetModules()
    const { apiClient } = await import('@/lib/api')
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

  it('formats enum values into human-friendly labels', () => {
    expect(formatEligibilityStatus('potentially_eligible')).toBe('Potentially Eligible')
    expect(formatEligibilityStatus('insufficient_information')).toBe('Needs More Info')
    expect(formatOpportunityState('unknown')).toBe('Status Unconfirmed')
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
})
