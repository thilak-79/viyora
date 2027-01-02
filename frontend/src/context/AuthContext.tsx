/* eslint-disable react-refresh/only-export-components */
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import type { Session } from '@supabase/supabase-js'
import { authMode, setActiveAccessToken } from '@/lib/auth-session'
import { authConfigurationError, getSupabaseClient } from '@/lib/supabase'

interface AuthContextValue {
  mode: typeof authMode
  ready: boolean
  session: Session | null
  error: string | null
  notice: string | null
  signIn: (email: string, password: string) => Promise<void>
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const [ready, setReady] = useState(authMode === 'session')
  const [error, setError] = useState(authConfigurationError)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    if (authMode !== 'supabase' || authConfigurationError()) return
    let disposed = false
    const timeout = window.setTimeout(() => {
      if (!disposed) setError('Unable to initialize authentication. Reload and try again.')
    }, 20000)
    try {
      const { data: { subscription } } =
        getSupabaseClient().auth.onAuthStateChange((_event, nextSession) => {
          // Keep this callback synchronous, including when the SDK refreshes the token.
          if (disposed) return
          window.clearTimeout(timeout)
          setActiveAccessToken(nextSession?.access_token ?? null)
          setSession(nextSession)
          setError(null)
          setReady(true)
        })
      return () => {
        disposed = true
        window.clearTimeout(timeout)
        subscription.unsubscribe()
        setActiveAccessToken(null)
      }
    } catch {
      window.clearTimeout(timeout)
      queueMicrotask(() => {
        if (!disposed) setError('Unable to initialize authentication. Check configuration.')
      })
      return () => {
        disposed = true
        setActiveAccessToken(null)
      }
    }
  }, [])

  const signIn = async (email: string, password: string) => {
    setNotice(null)
    const { error: signInError } = await getSupabaseClient().auth.signInWithPassword({
      email: email.trim(),
      password,
    })
    if (signInError) throw new Error('Unable to sign in. Check your credentials and try again.')
    // The SDK event updates session and bearer token before mounting the workspace.
  }

  const signOut = async () => {
    try {
      const { error: signOutError } = await getSupabaseClient().auth.signOut({ scope: 'local' })
      if (signOutError) {
        setNotice('Could not confirm server sign-out. If still signed in, retry.')
      } else {
        // SIGNED_OUT has already removed the old token. Do not overwrite a
        // newer session if another tab signed in during the server request.
        setNotice(null)
      }
    } catch {
      setNotice('Could not confirm sign-out. Check your connection and retry.')
    }
  }

  return (
    <AuthContext.Provider value={{ mode: authMode, ready, session, error, notice, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used within AuthProvider')
  return value
}
