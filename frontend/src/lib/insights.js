// Small pure helpers for the screens. No React and no network, so they are easy to read and to test.
import { money, percent } from './format'

// Why a product moved, in the same plain words the written explanation uses.
const REASONS = {
  volume: 'mostly because of the number of units sold',
  price: 'mostly because of the average price',
  mix: 'mostly because buyers moved between products',
  new: 'because it had no sales before',
  discontinued: 'because it had no sales this period',
  other: 'because of returns or adjustments',
}

export function reasonFor(dominant) {
  return REASONS[dominant] || ''
}

// One line for a cause card: "a fall of ₹36,580, 60.3% of the change, mostly because of ..."
export function causeLine(driver, totalChange, currency) {
  const against = Math.sign(driver.change) !== Math.sign(totalChange) && totalChange !== 0
  const size = `${driver.change < 0 ? 'A fall' : 'A rise'} of ${money(driver.change, currency)}`
  const share = against ? 'It offsets part of the overall change' : `${percent(driver.share)} of the overall change`
  const why = reasonFor(driver.dominant)
  return { size, share, why }
}

// Counts for the start page, from the list of saved analyses.
export function summarize(items) {
  const out = { total: items.length, fell: 0, rose: 0, flat: 0, biggestFall: null, latest: items[0] || null }
  for (const item of items) {
    if (item.direction === 'decrease') out.fell += 1
    else if (item.direction === 'increase') out.rose += 1
    else out.flat += 1
    if (item.total_change < 0 && (!out.biggestFall || item.total_change < out.biggestFall.total_change)) {
      out.biggestFall = item
    }
  }
  return out
}

export const SORTS = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'fall', label: 'Biggest fall first' },
  { value: 'rise', label: 'Biggest rise first' },
]

const byDate = (a, b) => (a.created_at < b.created_at ? -1 : a.created_at > b.created_at ? 1 : a.id - b.id)

// Search by title, keep falls or rises, then sort. Returns a new list.
export function arrange(items, { query = '', show = 'all', sort = 'newest' } = {}) {
  const needle = query.trim().toLowerCase()
  const kept = items.filter((item) => {
    if (needle && !item.title.toLowerCase().includes(needle)) return false
    if (show === 'fell') return item.direction === 'decrease'
    if (show === 'rose') return item.direction === 'increase'
    return true
  })
  const sorted = [...kept]
  if (sort === 'oldest') sorted.sort(byDate)
  else if (sort === 'fall') sorted.sort((a, b) => a.total_change - b.total_change)
  else if (sort === 'rise') sorted.sort((a, b) => b.total_change - a.total_change)
  else sorted.sort((a, b) => byDate(b, a))
  return sorted
}

// Products from two analyses side by side, biggest movers first.
export function joinProducts(a, b) {
  const rows = new Map()
  for (const r of a.tables.product) rows.set(r.name, { name: r.name, a: r.change, b: null })
  for (const r of b.tables.product) {
    const row = rows.get(r.name) || { name: r.name, a: null, b: null }
    row.b = r.change
    rows.set(r.name, row)
  }
  const size = (r) => Math.abs(r.a || 0) + Math.abs(r.b || 0)
  return [...rows.values()].sort((x, y) => size(y) - size(x))
}

// Ids from a query string like ?a=3&b=7. Anything that is not a whole number is ignored.
export function readPair(search) {
  const params = new URLSearchParams(search)
  const pick = (k) => (/^\d{1,9}$/.test(params.get(k) || '') ? params.get(k) : '')
  return { a: pick('a'), b: pick('b') }
}
