import { useEffect, useRef, useState } from 'react'
import { peek } from '../api/client'

// Show what we already have straight away, then quietly fetch a fresh copy.
// `loading` is true only when there is nothing to show yet.
export default function useResource(key, load) {
  const start = () => {
    const saved = peek(key)
    return saved !== undefined
      ? { data: saved, error: '', loading: false }
      : { data: null, error: '', loading: true }
  }
  const [state, setState] = useState(start)
  const [attempt, setAttempt] = useState(0)
  const loader = useRef(load)

  useEffect(() => {
    loader.current = load
  })

  useEffect(() => {
    let cancelled = false
    const saved = peek(key)
    setState(
      saved !== undefined ? { data: saved, error: '', loading: false } : { data: null, error: '', loading: true },
    )
    loader
      .current()
      .then((data) => {
        if (!cancelled) setState({ data, error: '', loading: false })
      })
      .catch((err) => {
        if (!cancelled) setState({ data: saved ?? null, error: err.message, loading: false })
      })
    return () => {
      cancelled = true
    }
  }, [key, attempt])

  return { ...state, reload: () => setAttempt((a) => a + 1) }
}
