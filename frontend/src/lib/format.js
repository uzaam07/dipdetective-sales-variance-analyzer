const SYMBOLS = { INR: '\u20b9', USD: '$', EUR: '\u20ac', GBP: '\u00a3' }
export const MINUS = '\u2212'

export const CURRENCIES = [
  { code: 'INR', label: 'Indian rupee (\u20b9)' },
  { code: 'USD', label: 'US dollar ($)' },
  { code: 'EUR', label: 'Euro (\u20ac)' },
  { code: 'GBP', label: 'British pound (\u00a3)' },
]

// Indian grouping (lakh, crore) for rupees, western grouping for everything else.
export function money(value, currency = 'INR') {
  const n = Math.round(Math.abs(Number(value) || 0))
  const locale = currency === 'INR' ? 'en-IN' : 'en-US'
  return `${SYMBOLS[currency] ?? ''}${new Intl.NumberFormat(locale).format(n)}`
}

export function signedMoney(value, currency = 'INR') {
  const n = Math.round(Number(value) || 0)
  if (n === 0) return money(0, currency)
  return (n < 0 ? MINUS : '+') + money(n, currency)
}

export function changeWord(value) {
  const n = Math.round(Number(value) || 0)
  if (n < 0) return 'down'
  return n > 0 ? 'up' : 'no change'
}

export function changeClass(value) {
  const n = Math.round(Number(value) || 0)
  if (n < 0) return 'neg'
  return n > 0 ? 'pos' : ''
}

export function percent(fraction) {
  if (fraction === null || fraction === undefined) return '\u2013'
  const v = fraction * 100
  return `${v < 0 ? MINUS : ''}${Math.abs(v).toFixed(1)}%`
}

export function signedPercent(value) {
  if (value === null || value === undefined) return ''
  const rounded = Math.round(value * 10) / 10
  if (rounded === 0) return '0.0%'
  return `${rounded < 0 ? MINUS : '+'}${Math.abs(rounded).toFixed(1)}%`
}

function trim(x) {
  return x.toFixed(1).replace(/\.0$/, '')
}

// Short labels for chart bars: \u20b91.2 L, \u20b94.5 Cr, $12.3k
export function compactMoney(value, currency = 'INR') {
  const a = Math.abs(Number(value) || 0)
  const symbol = SYMBOLS[currency] ?? ''
  if (currency === 'INR') {
    if (a >= 1e7) return `${symbol}${trim(a / 1e7)} Cr`
    if (a >= 1e5) return `${symbol}${trim(a / 1e5)} L`
  } else {
    if (a >= 1e9) return `${symbol}${trim(a / 1e9)}B`
    if (a >= 1e6) return `${symbol}${trim(a / 1e6)}M`
  }
  if (a >= 1e3) return `${symbol}${trim(a / 1e3)}k`
  return `${symbol}${Math.round(a)}`
}

export function signedCompact(value, currency = 'INR') {
  const n = Number(value) || 0
  if (Math.round(n) === 0) return compactMoney(0, currency)
  return (n < 0 ? MINUS : '+') + compactMoney(n, currency)
}

export function longDate(iso) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}
