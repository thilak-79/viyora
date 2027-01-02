/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'

import type { ProfileInput } from '@/types/profile'
import { apiClient } from '@/lib/api'
import { profileStorageKeys } from '@/lib/auth-session'

export type DataSourceMode = 'api' | 'mock'

interface ProfileContextValue {
  profile: ProfileInput | null
  profileId: string | null
  runId: string | null
  dataSourceMode: DataSourceMode
  setProfile: (profile: ProfileInput) => void
  setProfileId: (id: string | null) => void
  setRunId: (id: string | null) => void
  setDataSourceMode: (mode: DataSourceMode) => void
  clearProfile: () => void
}

const ProfileContext = createContext<ProfileContextValue | undefined>(undefined)

export function ProfileProvider({ children, userId }: { children: ReactNode; userId?: string }) {
  const keys = profileStorageKeys(userId)
  const [profile, setProfileState] = useState<ProfileInput | null>(null)
  const [profileId, setProfileIdState] = useState<string | null>(() => {
    try {
      return window.localStorage.getItem(keys.profileId)
    } catch {
      return null
    }
  })
  const [runId, setRunIdState] = useState<string | null>(() => {
    try {
      return window.localStorage.getItem(keys.runId)
    } catch {
      return null
    }
  })
  const [dataSourceMode, setDataSourceMode] = useState<DataSourceMode>('api')
    useEffect(() => {
      if (
        dataSourceMode !== 'api' ||
        !profileId ||
        profile !== null
      ) {
        return
      }

      let cancelled = false

      async function restoreProfile() {
        if (!profileId) return

        try {
          const restoredProfile =
            await apiClient.getProfile(profileId)

          if (!cancelled) {
            setProfileState(restoredProfile)
          }
        } catch {
        if (!cancelled) {
          console.warn(
            'Unable to restore saved business profile.',
          )
        }
      }
    }

    void restoreProfile()

    return () => {
      cancelled = true
    }
  }, [dataSourceMode, profileId, profile])

  const setProfileId = (id: string | null) => {
    setProfileIdState(id)
    try {
      if (id) window.localStorage.setItem(keys.profileId, id)
      else window.localStorage.removeItem(keys.profileId)
    } catch {
      // ignore storage errors
    }
  }

  const setRunId = (id: string | null) => {
    setRunIdState(id)
    try {
      if (id) window.localStorage.setItem(keys.runId, id)
      else window.localStorage.removeItem(keys.runId)
    } catch {
      // ignore storage errors
    }
  }

  const setProfile = (next: ProfileInput) => {
    setProfileState(next)
  }

  const clearProfile = () => {
    setProfileState(null)
    setProfileId(null)
    setRunId(null)
  }

  return (
    <ProfileContext.Provider
      value={{
        profile,
        profileId,
        runId,
        dataSourceMode,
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
