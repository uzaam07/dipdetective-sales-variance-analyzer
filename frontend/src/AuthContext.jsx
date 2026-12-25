import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, clearCache, clearToken, getToken, setToken, setUnauthorizedHandler, TOKEN_KEY } from './api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(() => !getToken())
  const [sessionEnded, setSessionEnded] = useState(false)

  // Any 401 from the API means the token is gone or expired.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearToken()
      clearCache()
      setUser(null)
      setSessionEnded(true)
    })
    return () => setUnauthorizedHandler(null)
  }, [])

  // Pick up an existing session when the page loads.
  useEffect(() => {
    if (!getToken()) return undefined
    let cancelled = false
    api
      .me()
      .then((me) => {
        if (!cancelled) setUser(me)
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setReady(true)
      })
    return () => {
      cancelled = true
    }
  }, [])

  // Signing out in one tab signs out every tab.
  useEffect(() => {
    const onStorage = (event) => {
      if (event.key === TOKEN_KEY && !event.newValue) {
        clearCache()
        setUser(null)
      }
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const start = useCallback((session) => {
    setToken(session.access_token)
    setUser(session.user)
    setSessionEnded(false)
  }, [])

  const login = useCallback(async (email, password) => start(await api.login(email, password)), [start])
  const register = useCallback(async (email, password) => start(await api.register(email, password)), [start])
  // Signs out on the server first (so the token stops working), then forgets it here.
  // Saved preferences are left alone on purpose.
  const logout = useCallback(async () => {
    await api.logout()
    clearToken()
    clearCache()
    setUser(null)
    setSessionEnded(false)
  }, [])

  const value = useMemo(
    () => ({ user, ready, sessionEnded, login, register, logout, adopt: start }),
    [user, ready, sessionEnded, login, register, logout, start],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
