/* eslint-disable react-refresh/only-export-components */
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { ApiError, apiClient } from '@/lib/api'
import type { ProfileInput } from '@/types/profile'

export type DataSourceMode = 'api' | 'mock'

interface ProfileContextValue {
  profile: ProfileInput | null
  profileId: string | null
  runId: string | null
  dataSourceMode: DataSourceMode
  isProfileLoading: boolean
  profileError: string | null
  setProfile: (profile: ProfileInput) => void
  setProfileId: (id: string | null) => void
  setRunId: (id: string | null) => void
  setDataSourceMode: (mode: DataSourceMode) => void
  clearProfile: () => void
}

const ProfileContext = createContext<ProfileContextValue | undefined>(undefined)

export function ProfileProvider({ children, owner }: { children: ReactNode; owner?: string }) {
  const profileKey = owner ? `viyora_profile_id:${owner}` : 'viyora_profile_id'
  const runKey = owner ? `viyora_run_id:${owner}` : 'viyora_run_id'
  const [profile, setProfileState] = useState<ProfileInput | null>(null)
  const [profileId, setProfileIdState] = useState<string | null>(() => {
    try {
      return window.localStorage.getItem(profileKey)
    } catch {
      return null
    }
  })
  const [runId, setRunIdState] = useState<string | null>(() => {
    try {
      return window.localStorage.getItem(runKey)
    } catch {
      return null
    }
  })
  const [dataSourceMode, setDataSourceMode] = useState<DataSourceMode>('api')
  const [isProfileLoading, setIsProfileLoading] = useState(false)
  const [profileError, setProfileError] = useState<string | null>(null)

  const setProfileId = useCallback((id: string | null) => {
    setProfileIdState(id)
    try {
      if (id) window.localStorage.setItem(profileKey, id)
      else window.localStorage.removeItem(profileKey)
    } catch {
      // ignore storage errors
    }
  }, [profileKey])

  const setRunId = useCallback((id: string | null) => {
    setRunIdState(id)
    try {
      if (id) window.localStorage.setItem(runKey, id)
      else window.localStorage.removeItem(runKey)
    } catch {
      // ignore storage errors
    }
  }, [runKey])

  useEffect(() => {
    if (dataSourceMode !== 'api' || !profileId || profile !== null) return
    let cancelled = false

    Promise.resolve()
      .then(() => {
        if (!cancelled) {
          setIsProfileLoading(true)
          setProfileError(null)
        }
        return apiClient.getProfile(profileId)
      })
      .then((loaded) => {
        if (cancelled) return
        setProfileState({
          business_name: loaded.business_name,
          sector: loaded.sector,
          idea: loaded.idea,
          district: loaded.district,
          business_stage: loaded.business_stage,
          registered: loaded.registered,
          capital_lkr: loaded.capital_lkr,
          loan_request_lkr: loaded.loan_request_lkr,
          monthly_revenue_lkr: loaded.monthly_revenue_lkr,
          monthly_cost_lkr: loaded.monthly_cost_lkr,
          years_operating: loaded.years_operating,
          documents: loaded.documents,
        })
      })
      .catch((err) => {
        if (cancelled) return
        if (err instanceof ApiError && (err.status === 404 || err.status === 401)) {
          setProfileId(null)
          setRunId(null)
        } else {
          setProfileError(err instanceof Error ? err.message : 'Failed to restore profile.')
        }
      })
      .finally(() => {
        if (!cancelled) setIsProfileLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [dataSourceMode, profileId, profile, setProfileId, setRunId])

  const setProfile = (next: ProfileInput) => {
    setProfileState(next)
  }

  const clearProfile = () => {
    setProfileState(null)
    setProfileId(null)
    setRunId(null)
    setProfileError(null)
  }

  return (
    <ProfileContext.Provider
      value={{
        profile,
        profileId,
        runId,
        dataSourceMode,
        isProfileLoading,
        profileError,
        setProfile,
        setProfileId,
        setRunId,
        setDataSourceMode,
        clearProfile,
      }}
    >
      {children}
    </ProfileContext.Provider>
  )
}

export function useProfile() {
  const ctx = useContext(ProfileContext)
  if (!ctx) {
    throw new Error('useProfile must be used within a ProfileProvider')
  }
  return ctx
}
