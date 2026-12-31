import { createClient } from '@supabase/supabase-js'

export type AuthMode = 'local' | 'supabase'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL?.trim()
const publicKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY?.trim()
  || import.meta.env.VITE_SUPABASE_ANON_KEY?.trim()
const requestedMode = import.meta.env.VITE_AUTH_MODE?.trim().toLowerCase() || 'local'

if (!['local', 'session', 'supabase'].includes(requestedMode)) {
  throw new Error('VITE_AUTH_MODE must be local, session or supabase.')
}
export const AUTH_MODE: AuthMode = requestedMode === 'supabase' ? 'supabase' : 'local'
export const isSupabaseConfigured = Boolean(supabaseUrl && publicKey)
if (AUTH_MODE === 'supabase' && !isSupabaseConfigured) {
  throw new Error('Supabase mode requires a project URL and a public browser key.')
}
export const supabase = AUTH_MODE === 'supabase' && supabaseUrl && publicKey
  ? createClient(supabaseUrl, publicKey)
  : null
