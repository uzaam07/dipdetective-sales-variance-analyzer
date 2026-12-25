// Display choices that belong to this device, not to the account: sidebar, text size, density, motion.
const KEY = 'dipdetective.ui'

export const UI_DEFAULTS = { sidebar: 'open', density: 'comfortable', text: 'normal', motion: 'system' }
const ALLOWED = {
  sidebar: ['open', 'hidden'],
  density: ['comfortable', 'compact'],
  text: ['normal', 'large', 'larger'],
  motion: ['system', 'reduce'],
}

// Keeps only known keys with known values, so a stale or edited entry can never break the page.
export function cleanUi(raw) {
  const out = { ...UI_DEFAULTS }
  if (raw && typeof raw === 'object') {
    for (const key of Object.keys(ALLOWED)) {
      if (ALLOWED[key].includes(raw[key])) out[key] = raw[key]
    }
  }
  return out
}

export function readUi() {
  try {
    return cleanUi(JSON.parse(localStorage.getItem(KEY)))
  } catch {
    return { ...UI_DEFAULTS }
  }
}

export function writeUi(ui) {
  try {
    localStorage.setItem(KEY, JSON.stringify(ui))
  } catch {
    // Storage blocked: the choice lasts until the page closes.
  }
}

// The stylesheet reads these attributes on the root element.
export function applyUi(ui) {
  const root = document.documentElement
  root.setAttribute('data-density', ui.density)
  root.setAttribute('data-text', ui.text)
  root.setAttribute('data-motion', ui.motion)
}
