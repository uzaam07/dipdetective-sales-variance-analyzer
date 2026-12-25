import { useSyncExternalStore } from 'react'

const QUERY = '(min-width: 60rem)'

function subscribe(onChange) {
  const media = window.matchMedia(QUERY)
  media.addEventListener('change', onChange)
  return () => media.removeEventListener('change', onChange)
}

// True when the screen is wide enough for the sidebar to sit beside the page.
export default function useWide() {
  return useSyncExternalStore(subscribe, () => window.matchMedia(QUERY).matches, () => true)
}
