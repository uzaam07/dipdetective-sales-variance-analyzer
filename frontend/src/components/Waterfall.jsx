import { compactMoney, money, signedCompact, signedMoney } from '../lib/format'

const W = 760
const H = 380
const TOP = 44
const BOTTOM = 64
const SIDE = 16
const SHORT = { 'Previous period': 'Before', 'Current period': 'Now', 'All other products': 'All other' }

function shorten(text, max = 11) {
  const t = SHORT[text] ?? text
  return t.length > max ? `${t.slice(0, max - 1)}…` : t
}

// Hand-drawn SVG: no chart library, so nothing to load and nothing to break.
export default function Waterfall({ steps, currency }) {
  let level = 0
  const bars = steps.map((s) => {
    if (s.kind === 'total') {
      level = s.value
      return { ...s, from: null, to: s.value }
    }
    const from = level
    level += s.value
    return { ...s, from, to: level }
  })

  const levels = bars.flatMap((b) => (b.from === null ? [b.to] : [b.from, b.to]))
  const lo = Math.min(...levels)
  const hi = Math.max(...levels)
  const pad = (hi - lo) * 0.2 || Math.abs(hi) * 0.1 || 1
  const floor = lo - pad
  const ceil = hi + pad * 0.6
  const plotH = H - TOP - BOTTOM
  const y = (v) => TOP + ((ceil - v) / (ceil - floor)) * plotH
  const slot = (W - SIDE * 2) / bars.length
  const bw = slot * 0.6

  const description =
    `Revenue went from ${money(steps[0].value, currency)} to ${money(steps[steps.length - 1].value, currency)}. ` +
    steps
      .filter((s) => s.kind === 'step')
      .map((s) => `${s.label}: ${signedMoney(s.value, currency)}`)
      .join('; ')

  return (
    <figure className="chart">
      <div className="chart-scroll">
        <svg
          className="waterfall"
          viewBox={`0 0 ${W} ${H}`}
          width={W}
          height={H}
          role="img"
          aria-labelledby="wf-title wf-desc"
        >
          <title id="wf-title">Waterfall chart of the change in revenue</title>
          <desc id="wf-desc">{description}</desc>
          <line x1={SIDE} x2={W - SIDE} y1={y(floor)} y2={y(floor)} className="wf-axis" />
          {bars.map((b, i) => {
            const x = SIDE + i * slot + (slot - bw) / 2
            const top = b.from === null ? y(b.to) : y(Math.max(b.from, b.to))
            const bottom = b.from === null ? y(floor) : y(Math.min(b.from, b.to))
            const height = Math.max(bottom - top, 2)
            const kind = b.kind === 'total' ? (i === bars.length - 1 ? 'wf-total wf-now' : 'wf-total') : b.value < 0 ? 'wf-down' : 'wf-up'
            const next = bars[i + 1]
            return (
              <g key={`${b.label}-${i}`}>
                <title>{`${b.label}: ${b.kind === 'total' ? money(b.value, currency) : signedMoney(b.value, currency)}`}</title>
                <rect x={x} y={top} width={bw} height={height} className={kind} />
                <text x={x + bw / 2} y={top - 9} textAnchor="middle" className="wf-value">
                  {b.kind === 'total' ? compactMoney(b.value, currency) : signedCompact(b.value, currency)}
                </text>
                <text x={x + bw / 2} y={H - BOTTOM + 28} textAnchor="middle" className="wf-cat">
                  {shorten(b.label)}
                </text>
                {next && (
                  <line x1={x + bw} x2={SIDE + (i + 1) * slot + (slot - bw) / 2} y1={y(b.to)} y2={y(b.to)} className="wf-link" />
                )}
              </g>
            )
          })}
        </svg>
      </div>
      <figcaption className="hint">
        The vertical axis starts at {money(floor, currency)}, not zero, so the changes are easy to see.
      </figcaption>
    </figure>
  )
}
