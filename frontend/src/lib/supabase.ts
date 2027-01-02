import { createClient, type SupabaseClient } from '@supabase/supabase-js'
import { authMode } from '@/lib/auth-session'

const url = (import.meta.env.VITE_SUPABASE_URL as string | undefined)?.trim()
const publishableKey = (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined)?.trim()

export function authConfigurationError(): string | null {
  if (authMode === 'invalid') return 'VITE_AUTH_MODE must be session or supabase.'
  if (authMode === 'session') return null
  try {
    const parsed = new URL(url ?? '')
    if (parsed.protocol !== 'https:' || !parsed.hostname.endsWith('.supabase.co') ||
      parsed.username || parsed.password || parsed.search || parsed.hash ||
      (parsed.port && parsed.port !== '443') || parsed.pathname !== '/') {
      return 'Configure the HTTPS Supabase project URL.'
    }
  } catch {
    return 'Configure the HTTPS Supabase project URL.'
  }
  if (!publishableKey?.startsWith('sb_publishable_')) {
    return 'Configure a Supabase publishable key.'
  }
  return null
}

let client: SupabaseClient | null = null

export function getSupabaseClient(): SupabaseClient {
  if (authMode !== 'supabase' || authConfigurationError() || !url || !publishableKey) {
    throw new Error('Supabase authentication is not configured.')
  }
  if (!client) {
    client = createClient(url, publishableKey, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: false,
      },
    })
  }
  return client
}
