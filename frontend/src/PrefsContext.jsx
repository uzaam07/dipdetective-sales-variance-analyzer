import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useAuth } from './AuthContext'
import { api } from './api/client'

const KEY = 'dipdetective.prefs'
export const DEFAULTS = { theme: 'system', currency: 'INR', period: 'month' }
const ALLOWED = {
  theme: ['system', 'light', 'dark'],
  currency: ['INR', 'USD', 'EUR', 'GBP'],
  period: ['month', 'week', 'year'],
}

// Keep only known keys with known values, so a damaged or tampered entry cannot break the app.
function clean(raw) {
  const out = { ...DEFAULTS }
  if (raw && typeof raw === 'object') {
    for (const name of Object.keys(ALLOWED)) {
      if (ALLOWED[name].includes(raw[name])) out[name] = raw[name]
    }
  }
  return out
}

function readLocal() {
  try {
    return clean(JSON.parse(localStorage.getItem(KEY)))
  } catch {
    return { ...DEFAULTS }
  }
}

function writeLocal(prefs) {
  try {
    localStorage.setItem(KEY, JSON.stringify(prefs))
  } catch {
    // Storage blocked: settings last until the page closes.
  }
}

function applyTheme(theme) {
  const root = document.documentElement
  if (theme === 'light' || theme === 'dark') root.setAttribute('data-theme', theme)
  else root.removeAttribute('data-theme')
}

const isDefault = (p) => Object.keys(DEFAULTS).every((k) => p[k] === DEFAULTS[k])

const PrefsContext = createContext(null)

export function PrefsProvider({ children }) {
  const { user } = useAuth()
  const userId = user?.id
  const [prefs, setPrefs] = useState(readLocal)

  useEffect(() => {
    applyTheme(prefs.theme)
    writeLocal(prefs)
  }, [prefs])

  // Another tab changed a setting.
  useEffect(() => {
    const onStorage = (event) => {
      if (event.key === KEY) setPrefs(readLocal())
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  // After sign-in the account's saved settings follow the person to this device.
  // If the account has none yet but this device does, those are saved to the account.
  useEffect(() => {
    if (!userId) return undefined
    let cancelled = false
    api
      .getPreferences()
      .then((server) => {
        if (cancelled) return
        const local = readLocal()
        if (isDefault(clean(server)) && !isDefault(local)) api.savePreferences(local).catch(() => {})
        else setPrefs(clean(server))
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [userId])

  // Returns true when the change reached the account, false when it is only saved on this device.
  const update = useCallback(
    async (patch) => {
      setPrefs((current) => clean({ ...current, ...patch }))
      if (!userId) return true
      try {
        await api.savePreferences(patch)
        return true
      } catch {
        return false
      }
    },
    [userId],
  )

  const value = useMemo(() => ({ prefs, update }), [prefs, update])
  return <PrefsContext.Provider value={value}>{children}</PrefsContext.Provider>
}

export function usePrefs() {
  const ctx = useContext(PrefsContext)
  if (!ctx) throw new Error('usePrefs must be used inside PrefsProvider')
  return ctx
}
