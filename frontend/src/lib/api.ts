import { AUTH_MODE, supabase } from '@/lib/supabase'
import type {
  Accepted,
  AssessmentRequest,
  AssessmentResponse,
  HealthResponse,
  Opportunity,
  ProfilePatch,
} from '@/types/api'
import type { BusinessProfile, ProfileInput } from '@/types/profile'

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

async function getAuthHeaders(): Promise<Record<string, string>> {
  if (AUTH_MODE === 'supabase' && supabase) {
    const { data } = await supabase.auth.getSession()
    const token = data.session?.access_token
    return token ? { Authorization: `Bearer ${token}` } : {}
  }
  return { 'X-Viyora-Session': getOrCreateSessionId() }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const isProtected = path !== '/api/v1/health'
  const authHeaders = isProtected ? await getAuthHeaders() : {}
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders,
      ...init?.headers,
    },
  })

  if (!res.ok) {
    let detail = `Request failed with status ${res.status}`
    try {
      const body = (await res.json()) as { detail?: string }
      if (body?.detail) detail = body.detail
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(res.status, detail)
  }

  return (await res.json()) as T
}

export const apiClient = {
  getHealth: () => requestJson<HealthResponse>('/api/v1/health'),

  createProfile: (body: ProfileInput) =>
    requestJson<BusinessProfile>('/api/v1/profiles', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  getProfile: (profileId: string) =>
    requestJson<BusinessProfile>(`/api/v1/profiles/${profileId}`),

  patchProfile: (profileId: string, body: ProfilePatch) =>
    requestJson<BusinessProfile>(`/api/v1/profiles/${profileId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),

  createAssessment: (body: AssessmentRequest, idempotencyKey?: string) =>
    requestJson<Accepted>('/api/v1/assessments', {
      method: 'POST',
      headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
      body: JSON.stringify(body),
    }),

  getAssessment: (runId: string) =>
    requestJson<AssessmentResponse>(`/api/v1/assessments/${runId}`),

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
        headers: {
          'X-Viyora-Session': getOrCreateSessionId(),
        },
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
}
