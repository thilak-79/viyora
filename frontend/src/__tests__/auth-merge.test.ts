import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiClient } from '@/lib/api'

const getSession = vi.hoisted(() => vi.fn())
vi.mock('@/lib/supabase', () => ({
  AUTH_MODE: 'supabase',
  supabase: { auth: { getSession } },
}))

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  getSession.mockReset()
})

describe('PR 13: Supabase and the full-stack API client', () => {
  it('keeps health public and uses the current bearer token for JSON, HTML and PDF', async () => {
    const send = vi.fn()
      .mockResolvedValueOnce(Response.json({ status: 'ok' }))
      .mockResolvedValueOnce(Response.json({ ranked_opportunities: [] }))
      .mockResolvedValueOnce(new Response('<p>Saved</p>'))
      .mockResolvedValueOnce(new Response('demo', { headers: { 'Content-Type': 'application/pdf' } }))
    vi.stubGlobal('fetch', send)
    const session = (token: string) => ({ data: { session: { access_token: token } }, error: null })
    getSession.mockResolvedValueOnce(session('first')).mockResolvedValue(session('renewed'))
    await apiClient.getHealth()
    expect(getSession).not.toHaveBeenCalled()
    await apiClient.getOpportunityRanking('run')
    expect(await apiClient.getAssessmentReportHtml('run')).toBe('<p>Saved</p>')
    expect((await apiClient.getAssessmentReportPdf('run')).size).toBe(4)
    const headers = send.mock.calls.map(([, options]) => new Headers(options.headers))
    expect(headers.map(h => h.get('Authorization'))).toEqual([
      null, 'Bearer first', 'Bearer renewed', 'Bearer renewed',
    ])
    for (const h of headers) expect(h.has('X-Viyora-Session')).toBe(false)
  })

  it('does not downgrade to a local session if the signed-in session is missing', async () => {
    const send = vi.fn()
    vi.stubGlobal('fetch', send)
    getSession.mockResolvedValue({ data: { session: null }, error: null })
    await expect(apiClient.getAssessment('run')).rejects.toMatchObject({ status: 401 })
    await expect(apiClient.getAssessmentReportHtml('run')).rejects.toMatchObject({ status: 401 })
    await expect(apiClient.getAssessmentReportPdf('run')).rejects.toMatchObject({ status: 401 })
    expect(send).not.toHaveBeenCalled()
  })
})
