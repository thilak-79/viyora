// A token is held in memory for API calls, from the SDK's auth events.
// Supabase itself owns persisted session storage and automatic token refresh.
export type AuthMode = 'session' | 'supabase' | 'invalid'

export function parseAuthMode(value: string | undefined): AuthMode {
  if (value === undefined || value === '' || value === 'session') return 'session'
  if (value === 'supabase') return 'supabase'
  return 'invalid'
}

export const authMode = parseAuthMode(import.meta.env.VITE_AUTH_MODE as string | undefined)

let activeAccessToken: string | null = null

export function setActiveAccessToken(token: string | null) {
  activeAccessToken = token
}

export function getAuthHeaders(
  mode: AuthMode,
  localSessionId: () => string,
): Record<string, string> | null {
  if (mode === 'session') return { 'X-Viyora-Session': localSessionId() }
  if (mode === 'supabase' && activeAccessToken) {
    return { Authorization: `Bearer ${activeAccessToken}` }
  }
  // Never fall back to local session headers in authenticated mode.
  return null
}

export function profileStorageKeys(userId?: string) {
  const suffix = userId ? `:supabase:${userId}` : ''
  return {
    profileId: `viyora_profile_id${suffix}`,
    runId: `viyora_run_id${suffix}`,
  }
}
