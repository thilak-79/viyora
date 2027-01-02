import { afterEach, describe, expect, it, vi } from 'vitest'

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.resetModules()
})

describe('Viyora authentication boundaries', () => {
  it('keeps the original local storage keys and isolates authenticated workspaces', async () => {
    const { profileStorageKeys } = await import('@/lib/auth-session')
    expect(profileStorageKeys()).toEqual({
      profileId: 'viyora_profile_id', runId: 'viyora_run_id',
    })
    expect(profileStorageKeys('member-a')).not.toEqual(profileStorageKeys('member-b'))
    expect(profileStorageKeys('member-a')).not.toEqual(profileStorageKeys())
    expect(profileStorageKeys('member-a')).toEqual(profileStorageKeys('member-a'))
  })

  it('uses session headers only in explicitly local or default session mode', async () => {
    vi.stubEnv('VITE_AUTH_MODE', 'session')
    const { getAuthHeaders, parseAuthMode, setActiveAccessToken } = await import('@/lib/auth-session')
    expect(parseAuthMode(undefined)).toBe('session')
    expect(parseAuthMode('unexpected')).toBe('invalid')
    const sessionId = vi.fn(() => 'local-session')
    setActiveAccessToken('authenticated-token')
    expect(getAuthHeaders('session', sessionId)).toEqual({ 'X-Viyora-Session': 'local-session' })
    expect(getAuthHeaders('invalid', sessionId)).toBeNull()
    expect(sessionId).toHaveBeenCalledTimes(1)
  })

  it('blocks all protected endpoints without a bearer token in Supabase mode', async () => {
    vi.stubEnv('VITE_AUTH_MODE', 'supabase')
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.test')
    const fetchMock = vi.fn<typeof fetch>()
    vi.stubGlobal('fetch', fetchMock)
    const { apiClient } = await import('@/lib/api')
    await expect(apiClient.getAssessment('run')).rejects.toMatchObject({ status: 401 })
    await expect(apiClient.getAssessmentReportHtml('run')).rejects.toMatchObject({ status: 401 })
    await expect(apiClient.getAssessmentReportPdf('run')).rejects.toMatchObject({ status: 401 })
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('sends bearer tokens on JSON, HTML and PDF requests, and uses refreshed tokens', async () => {
    vi.stubEnv('VITE_AUTH_MODE', 'supabase')
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.test')
    const fetchMock = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(new Response('{}', { status: 200 }))
      .mockResolvedValueOnce(new Response('<html>report</html>'))
      .mockResolvedValueOnce(new Response('%PDF-example', {
        headers: { 'content-type': 'application/pdf' },
      }))
    vi.stubGlobal('fetch', fetchMock)
    const { setActiveAccessToken } = await import('@/lib/auth-session')
    const { apiClient } = await import('@/lib/api')
    setActiveAccessToken('first-token')
    await apiClient.getAssessment('run')
    setActiveAccessToken('refreshed-token')
    await apiClient.getAssessmentReportHtml('run')
    await apiClient.getAssessmentReportPdf('run')
    for (const [index, expected] of ['first-token', 'refreshed-token', 'refreshed-token'].entries()) {
      const headers = new Headers(fetchMock.mock.calls[index]?.[1]?.headers)
      expect(headers.get('Authorization')).toBe(`Bearer ${expected}`)
      expect(headers.has('X-Viyora-Session')).toBe(false)
    }
    setActiveAccessToken(null)
    await expect(apiClient.getAssessment('run')).rejects.toMatchObject({ status: 401 })
    expect(fetchMock).toHaveBeenCalledTimes(3)
  })

  it('does not transmit a token to a non-loopback HTTP API', async () => {
    vi.stubEnv('VITE_AUTH_MODE', 'supabase')
    vi.stubEnv('VITE_API_BASE_URL', 'http://api.example.test')
    const fetchMock = vi.fn<typeof fetch>()
    vi.stubGlobal('fetch', fetchMock)
    const { setActiveAccessToken } = await import('@/lib/auth-session')
    const { apiClient } = await import('@/lib/api')
    setActiveAccessToken('test-token')
    await expect(apiClient.getAssessment('run')).rejects.toMatchObject({ status: 400 })
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('keeps the health endpoint public without creating authentication headers', async () => {
    vi.stubEnv('VITE_AUTH_MODE', 'supabase')
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.test')
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValueOnce(new Response('{}'))
    vi.stubGlobal('fetch', fetchMock)
    const { apiClient } = await import('@/lib/api')
    await apiClient.getHealth()
    const headers = new Headers(fetchMock.mock.calls[0]?.[1]?.headers)
    expect(headers.has('Authorization')).toBe(false)
    expect(headers.has('X-Viyora-Session')).toBe(false)
  })
})
