// On phones the on-screen keyboard can cover the field you are typing in.
// When a field gets focus, or the visible area shrinks, bring the field into view.
const FIELDS = 'input:not([type=radio]):not([type=checkbox]), select, textarea'

export function installKeyboardSafety() {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
  let timer = null

  function reveal() {
    const el = document.activeElement
    if (!(el instanceof HTMLElement) || !el.matches(FIELDS)) return
    el.scrollIntoView({ block: 'center', behavior: reduced.matches ? 'auto' : 'smooth' })
  }
  function soon() {
    window.clearTimeout(timer)
    timer = window.setTimeout(reveal, 300) // wait for the keyboard to finish opening
  }

  document.addEventListener('focusin', soon)
  window.visualViewport?.addEventListener('resize', soon)
  return () => {
    window.clearTimeout(timer)
    document.removeEventListener('focusin', soon)
    window.visualViewport?.removeEventListener('resize', soon)
  }
}
