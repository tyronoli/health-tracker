import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import * as authApi from '../api/auth'
import type { RegisterInput, User } from '../api/types'
import { AuthContext, type AuthContextValue } from './auth-context'
import { useQueryClient } from '@tanstack/react-query'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<'loading' | 'ready'>('loading')

  const queryClient = useQueryClient()

  // A different person must never see the previous person's cached data or selected profile.
  const forgetPreviousUser = useCallback(() => {
    queryClient.clear()
    try {
      localStorage.removeItem('ht-profile')
    } catch {
      // Storage can be blocked; nothing to clear then.
    }
  }, [queryClient])

  useEffect(() => {
    let cancelled = false
    authApi
      .getMe()
      .then((me) => {
        if (!cancelled) setUser(me)
      })
      .catch(() => {
        if (!cancelled) setUser(null) // a 401 simply means "not logged in"
      })
      .finally(() => {
        if (!cancelled) setStatus('ready')
      })
    return () => {
      cancelled = true
    }
  }, [])

    const login = useCallback(
    async (email: string, password: string) => {
      forgetPreviousUser()
      setUser(await authApi.login(email, password))
    },
    [forgetPreviousUser],
  )

  const register = useCallback(
    async (input: RegisterInput) => {
      forgetPreviousUser()
      setUser(await authApi.register(input))
    },
    [forgetPreviousUser],
  )

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } catch {
      // Already logged out, or offline: clear the local state either way.
    }
    forgetPreviousUser()
    setUser(null)
  }, [forgetPreviousUser])

    const updateProfile = useCallback(
    async (changes: Partial<Pick<User, 'display_name' | 'timezone'>>) => {
      setUser(await authApi.updateMe(changes))
      // The name and timezone appear in the profile list, and the timezone changes every time on screen.
      void queryClient.invalidateQueries()
    },
    [queryClient],
  )

  const value = useMemo<AuthContextValue>(
    () => ({ user, status, login, register, logout, updateProfile }),
    [user, status, login, register, logout, updateProfile],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}