import type {
  Accepted,
  AdvancedFinanceRequest,
  AdvancedFinanceResponse,
  AssessmentRequest,
  AssessmentResponse,
  HealthResponse,
  Opportunity,
  OpportunityRankingPreference,
  OpportunityRankingResponse,
  ProfilePatch,
} from '@/types/api'
import type { BusinessProfile, ProfileInput } from '@/types/profile'
import { authMode, getAuthHeaders } from '@/lib/auth-session'
import {
  toApiDocuments,
  toDisplayProfile,
} from '@/types/profile'

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || 'http://localhost:8000'
const SESSION_STORAGE_KEY = 'viyora_session_id'
const UUID_V4_REGEX = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

let cachedSessionId: string | null = null

export function getOrCreateSessionId(): string {
  if (cachedSessionId) return cachedSessionId

  try {
    const stored = window.localStorage.getItem(SESSION_STORAGE_KEY)
    if (stored && UUID_V4_REGEX.test(stored)) {
      cachedSessionId = stored
      return stored
    }
  } catch {
    // Ignore storage access errors
  }

  const generated = crypto.randomUUID()
  cachedSessionId = generated

  try {
    window.localStorage.setItem(SESSION_STORAGE_KEY, generated)
  } catch {
    // Ignore storage write errors
  }

  return generated
}

export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

function protectedHeaders(): Record<string, string> {
  if (authMode === 'supabase') {
    // Only send access tokens to HTTPS, or to a loopback API from a loopback UI.
    const url = new URL(API_BASE)
    const loopback = (hostname: string) => ['localhost', '127.0.0.1', '[::1]'].includes(hostname)
    const localHttp = url.protocol === 'http:' && loopback(url.hostname) &&
      loopback(window.location.hostname)
    if ((url.protocol !== 'https:' && !localHttp) || url.username || url.password ||
        url.search || url.hash) {
      throw new ApiError(400, 'Authenticated API requires a valid HTTPS URL (or local loopback).')
    }
  }
  const headers = getAuthHeaders(authMode, getOrCreateSessionId)
  if (!headers) throw new ApiError(401, 'Sign in before accessing this resource.')
  return headers
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const isProtected = path !== '/api/v1/health'
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(isProtected ? protectedHeaders() : {}),
      ...init?.headers,
    },
  })

  if (!res.ok) {
    let detail = `Request failed with status ${res.status}`
    try {
      const body = (await res.json()) as { detail?: unknown }
      if (typeof body?.detail === 'string') {
        detail = body.detail
      } else if (Array.isArray(body?.detail)) {
        const messages = body.detail.flatMap((item: { loc?: unknown; msg?: unknown } | null) =>
          typeof item?.msg === 'string'
            ? [`${Array.isArray(item.loc) ? item.loc.slice(1).join('.') + ': ' : ''}${item.msg}`]
            : [],
        )
        if (messages.length) detail = messages.join('; ')
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(res.status, detail)
  }

  return (await res.json()) as T
}

export const apiClient = {
  getHealth: () => requestJson<HealthResponse>('/api/v1/health'),

  calculateFinancialAnalysis: (body: AdvancedFinanceRequest) =>
    requestJson<AdvancedFinanceResponse>('/api/v1/finance/analysis', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  createProfile: (body: ProfileInput) =>
    requestJson<BusinessProfile>('/api/v1/profiles', {
      method: 'POST',
      body: JSON.stringify({
        ...body,
        documents: toApiDocuments(body.documents),
      }),
    }).then(toDisplayProfile),

  getProfile: (profileId: string) =>
    requestJson<BusinessProfile>(
      `/api/v1/profiles/${profileId}`,
    ).then(toDisplayProfile),

  patchProfile: (profileId: string, body: ProfilePatch) =>
    requestJson<BusinessProfile>(
      `/api/v1/profiles/${profileId}`,
      {
        method: 'PATCH',
        body: JSON.stringify({
          ...body,
          documents: toApiDocuments(body.documents),
        }),
      },
    ).then(toDisplayProfile),

  createAssessment: (body: AssessmentRequest, idempotencyKey?: string) =>
    requestJson<Accepted>('/api/v1/assessments', {
      method: 'POST',
      headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
      body: JSON.stringify(body),
    }),

  getAssessment: (runId: string) =>
    requestJson<AssessmentResponse>(`/api/v1/assessments/${runId}`),

  getOpportunityRanking: (runId: string, preferredType: OpportunityRankingPreference | null = null) =>
    requestJson<OpportunityRankingResponse>(
      `/api/v1/assessments/${encodeURIComponent(runId)}/ranking${preferredType ? `?preferred_type=${encodeURIComponent(preferredType)}` : ''}`,
    ),

  getOpportunityDetail: (opportunityId: string, runId: string) =>
    requestJson<Opportunity>(
      `/api/v1/opportunities/${encodeURIComponent(opportunityId)}?run_id=${encodeURIComponent(runId)}`,
    ),

  getAssessmentReportUrl: (runId: string) =>
    `${API_BASE}/api/v1/assessments/${encodeURIComponent(runId)}/report`,

    getAssessmentReportHtml: async (runId: string): Promise<string> => {
      const res = await fetch(
        `${API_BASE}/api/v1/assessments/${encodeURIComponent(runId)}/report`,
        {
          headers: protectedHeaders(),
        },
      )

      if (!res.ok) {
        let detail = `Failed to load report (${res.status})`

        try {
          const body = (await res.json()) as { detail?: string }
          if (body?.detail) detail = body.detail
        } catch {
          // ignore non-JSON error
        }

        throw new ApiError(res.status, detail)
      }

      return await res.text()
    },

    getAssessmentReportPdf: async (runId: string): Promise<Blob> => {
      const res = await fetch(
        `${API_BASE}/api/v1/assessments/${encodeURIComponent(runId)}/report/pdf`,
        {
          method: 'GET',
          headers: protectedHeaders(),
        },
      )

      if (!res.ok) {
        let detail = `Failed to download PDF (${res.status})`

        try {
          const body = (await res.json()) as { detail?: string }
          if (body?.detail) detail = body.detail
        } catch {
          // ignore non-JSON error
        }

        throw new ApiError(res.status, detail)
      }

      const contentType = res.headers.get('content-type')

      if (!contentType?.includes('application/pdf')) {
        throw new Error('Server did not return a PDF document')
      }

      return await res.blob()
    },
  }