import { createClient, type SupabaseClient } from '@supabase/supabase-js'

export type AuthMode = 'local' | 'supabase'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string | undefined
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined
const requestedMode = (import.meta.env.VITE_AUTH_MODE as string | undefined)?.toLowerCase()

export const isSupabaseConfigured = Boolean(supabaseUrl && supabaseAnonKey)

export const AUTH_MODE: AuthMode =
  requestedMode === 'supabase' && isSupabaseConfigured ? 'supabase' : 'local'

export const supabase: SupabaseClient | null = isSupabaseConfigured
  ? createClient(supabaseUrl!, supabaseAnonKey!)
  : null
