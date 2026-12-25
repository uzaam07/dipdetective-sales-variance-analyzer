import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { applyUi, cleanUi, readUi, writeUi } from './lib/ui'

const UiContext = createContext(null)

export function UiProvider({ children }) {
  const [ui, setUi] = useState(readUi)

  useEffect(() => {
    applyUi(ui)
    writeUi(ui)
  }, [ui])

  const set = useCallback((patch) => setUi((current) => cleanUi({ ...current, ...patch })), [])
  const value = useMemo(() => ({ ui, set }), [ui, set])
  return <UiContext.Provider value={value}>{children}</UiContext.Provider>
}

export function useUi() {
  return useContext(UiContext)
}
