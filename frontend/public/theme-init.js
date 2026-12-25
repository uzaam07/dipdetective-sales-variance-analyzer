// Runs before the page paints, so a saved choice never flashes the wrong colours, size or layout.
// The js class lets the stylesheet hide the phone drawer only when a script is there to open it.
document.documentElement.classList.add('js')
try {
  const prefs = JSON.parse(localStorage.getItem('dipdetective.prefs'))
  if (prefs && (prefs.theme === 'light' || prefs.theme === 'dark')) {
    document.documentElement.setAttribute('data-theme', prefs.theme)
  }
} catch {
  // Storage blocked or unreadable: follow the device setting.
}
try {
  const ui = JSON.parse(localStorage.getItem('dipdetective.ui'))
  const root = document.documentElement
  if (ui && ui.density === 'compact') root.setAttribute('data-density', ui.density)
  if (ui && (ui.text === 'large' || ui.text === 'larger')) root.setAttribute('data-text', ui.text)
  if (ui && ui.motion === 'reduce') root.setAttribute('data-motion', ui.motion)
} catch {
  // Same: the defaults apply.
}
