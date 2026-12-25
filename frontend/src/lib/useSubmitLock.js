import { useCallback, useRef } from 'react'

// A fast double tap can fire twice before the page re-renders, so a disabled button is not enough.
// This lock closes the gap: while one task runs, any second call is ignored.
export default function useSubmitLock() {
  const busy = useRef(false)
  return useCallback(async (task) => {
    if (busy.current) return undefined
    busy.current = true
    try {
      return await task()
    } finally {
      busy.current = false
    }
  }, [])
}
