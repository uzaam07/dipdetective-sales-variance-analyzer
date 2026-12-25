import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import DataTable from '../components/DataTable'
import { ErrorBox, Skeleton } from '../components/Status'
import Waterfall from '../components/Waterfall'
import { changeClass, changeWord, money, percent, signedMoney, signedPercent } from '../lib/format'
import { causeLine } from '../lib/insights'
import useResource from '../lib/useResource'
import useSubmitLock from '../lib/useSubmitLock'
import useTitle from '../lib/useTitle'

function headline(a) {
  const { total_change: change, pct_change: pct } = a.totals
  const p = pct === null ? '' : ` (${signedPercent(pct)})`
  if (a.direction === 'flat') return `Sales barely changed${p}`
  return `Sales ${change < 0 ? 'fell' : 'rose'} by ${money(change, a.currency)}${p}`
}

function ChangeCell({ value, currency }) {
  return (
    <span className={changeClass(value)}>
      {signedMoney(value, currency)} <span className="word">{changeWord(value)}</span>
    </span>
  )
}

function Signed({ value, currency }) {
  return <span className={changeClass(value)}>{signedMoney(value, currency)}</span>
}

const CONCENTRATION = {
  concentrated: 'Concentrated: a few causes explain most of it',
  moderate: 'Moderately concentrated',
  broad: 'Broad: many small causes',
  not_applicable: 'No overall change to split up',
}

export default function Result() {
  const { id } = useParams()
  const navigate = useNavigate()
  const state = useResource(`analysis:${id}`, () => api.getAnalysis(id))
  const once = useSubmitLock()
  const [exporting, setExporting] = useState('')
  const [actionError, setActionError] = useState('')
  const [copied, setCopied] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [done, setDone] = useState([])

  useTitle(state.data ? headline(state.data) : 'Analysis')

  function exportAs(format) {
    once(async () => {
      setExporting(format)
      setActionError('')
      try {
        await api.download(id, format)
      } catch (err) {
        setActionError(err.message)
      }
      setExporting('')
    })
  }

  function deleteThis() {
    once(async () => {
      setActionError('')
      try {
        await api.deleteAnalysis(Number(id))
        navigate('/history', { replace: true })
      } catch (err) {
        setActionError(err.message)
        setConfirming(false)
      }
    })
  }

  function toggleDone(step) {
    setDone((d) => (d.includes(step) ? d.filter((x) => x !== step) : [...d, step]))
  }

  if (state.loading) return <Skeleton variant="result" label="Loading the analysis" />
  if (!state.data) {
    return (
      <div className="narrow">
        <ErrorBox message={state.error} onRetry={state.reload} />
        <p>
          <Link to="/history">Back to past analyses</Link>
        </p>
      </div>
    )
  }

  const a = state.data
  const cur = a.currency
  const t = a.totals
  const paragraphs = a.narrative.split('\n\n')
  const drivers = a.drivers || []
  const steps = a.next_steps || []

  async function copyText() {
    try {
      await navigator.clipboard.writeText(`${headline(a)}\n\n${a.narrative}`)
      setCopied('done')
    } catch {
      setCopied('blocked')
    }
  }

  const productColumns = [
    { key: 'name', label: 'Product' },
    { key: 'previous', label: 'Previous', numeric: true, render: (r) => money(r.previous, cur) },
    { key: 'current', label: 'Current', numeric: true, render: (r) => money(r.current, cur) },
    { key: 'change', label: 'Change', numeric: true, render: (r) => <ChangeCell value={r.change} currency={cur} /> },
    { key: 'share', label: 'Share', numeric: true, render: (r) => percent(r.share) },
    { key: 'volume', label: 'Volume', numeric: true, render: (r) => <Signed value={r.volume} currency={cur} /> },
    { key: 'price', label: 'Price', numeric: true, render: (r) => <Signed value={r.price} currency={cur} /> },
    { key: 'mix', label: 'Mix', numeric: true, render: (r) => <Signed value={r.mix} currency={cur} /> },
  ]
  const simpleColumns = (first) => [
    { key: 'name', label: first },
    { key: 'previous', label: 'Previous', numeric: true, render: (r) => money(r.previous, cur) },
    { key: 'current', label: 'Current', numeric: true, render: (r) => money(r.current, cur) },
    { key: 'change', label: 'Change', numeric: true, render: (r) => <ChangeCell value={r.change} currency={cur} /> },
    { key: 'share', label: 'Share of change', numeric: true, render: (r) => percent(r.share) },
  ]
  const notes = [...(a.warnings || []), ...(a.notes || [])]
  const hasRegions = a.tables.region.length > 0

  return (
    <article className="result fade-in">
      <div className="result-grid">
        <div className="reading">
          <p className="crumb no-print">
            <Link to="/history">Back to past analyses</Link>
          </p>
          <p className="muted result-title">{a.title}</p>
          <div className="statement">
            <h1 className="headline">{headline(a)}</h1>
            <span className="stamp no-print" aria-hidden="true">
              Explained
            </span>
          </div>

          <nav className="jump no-print" aria-label="On this page">
            <a href="#explanation">Explanation</a>
            {drivers.length > 0 && <a href="#causes">Causes</a>}
            <a href="#chart">Chart</a>
            <a href="#products">Products</a>
            {hasRegions && <a href="#locations">Locations</a>}
            <a href="#time">Over time</a>
            {steps.length > 0 && <a href="#next">Check next</a>}
          </nav>

          <section id="explanation" aria-labelledby="explanation-title">
            <h2 id="explanation-title" className="visually-hidden">
              Explanation
            </h2>
            {paragraphs.map((p) => (
              <p className="narrative" key={p}>
                {p}
              </p>
            ))}
          </section>

          {drivers.length > 0 && (
            <section id="causes" className="block" aria-labelledby="causes-title">
              <h2 id="causes-title" className="section-title">
                Biggest causes
              </h2>
              <ol className="causes">
                {drivers.map((d) => {
                  const line = causeLine(d, t.total_change, cur)
                  return (
                    <li key={d.name}>
                      <span className="cause-rank" aria-hidden="true">
                        {d.rank}
                      </span>
                      <div>
                        <h3 className="cause-name">{d.name}</h3>
                        <p className={`cause-size ${changeClass(d.change)}`}>{line.size}</p>
                        <p className="muted">
                          {line.share}
                          {line.why ? `, ${line.why}` : ''}.
                        </p>
                        {d.top_region && <p className="muted">Most of it was in {d.top_region.name}.</p>}
                      </div>
                    </li>
                  )
                })}
              </ol>
            </section>
          )}

          <section id="chart" className="block" aria-labelledby="chart-title">
            <h2 id="chart-title" className="section-title">
              From the earlier period to now
            </h2>
            <Waterfall steps={a.waterfall} currency={cur} />
          </section>

          <section id="products" className="block" aria-labelledby="products-title">
            <h2 id="products-title" className="section-title">
              Products
            </h2>
            <DataTable caption="Change in revenue by product" columns={productColumns} rows={a.tables.product} initialRows={8} />
            <p className="hint">
              Volume is the change from selling more or fewer units. Price is the change from a different average
              price. Mix is the change from buyers moving between cheaper and pricier products. The three add up to the
              change.
            </p>
          </section>

          {hasRegions && (
            <section id="locations" className="block" aria-labelledby="regions-title">
              <h2 id="regions-title" className="section-title">
                Locations
              </h2>
              <DataTable
                caption="Change in revenue by location"
                columns={simpleColumns('Location')}
                rows={a.tables.region}
                initialRows={8}
              />
            </section>
          )}

          <section id="time" className="block" aria-labelledby="time-title">
            <h2 id="time-title" className="section-title">
              Across the period
            </h2>
            <DataTable
              caption={`Change in revenue by ${a.meta.granularity}`}
              columns={simpleColumns(a.meta.granularity === 'week' ? 'Week' : 'Day')}
              rows={a.tables.time}
              initialRows={10}
            />
          </section>

          {steps.length > 0 && (
            <section id="next" className="block no-print" aria-labelledby="next-title">
              <h2 id="next-title" className="section-title">
                What to check next
              </h2>
              <p className="hint">Tick things off as you check them. Ticks are not saved.</p>
              <ul className="checklist">
                {steps.map((step) => (
                  <li key={step}>
                    <label className="choice">
                      <input type="checkbox" checked={done.includes(step)} onChange={() => toggleDone(step)} />
                      <span className={done.includes(step) ? 'done' : undefined}>{step}</span>
                    </label>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <aside className="margin" aria-label="Key figures and notes">
          <dl className="figures">
            <div>
              <dt>Current period</dt>
              <dd>{a.periods.current.label}</dd>
              <dd className="big">{money(t.revenue_current, cur)}</dd>
            </div>
            <div>
              <dt>Earlier period</dt>
              <dd>{a.periods.previous.label}</dd>
              <dd className="big">{money(t.revenue_previous, cur)}</dd>
            </div>
            <div>
              <dt>Change</dt>
              <dd className={`big ${changeClass(t.total_change)}`}>
                {signedMoney(t.total_change, cur)} <span className="word">{changeWord(t.total_change)}</span>
              </dd>
            </div>
            <div>
              <dt>How it is spread</dt>
              <dd>{CONCENTRATION[a.concentration.label]}</dd>
            </div>
          </dl>

          {notes.length > 0 && (
            <div className="block">
              <h2 className="margin-title">Things to know</h2>
              <ul className="notes">
                {notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="block no-print">
            <h2 className="margin-title">Take it with you</h2>
            <div className="actions stack">
              <button type="button" className="button" disabled={Boolean(exporting)} onClick={() => exportAs('pdf')}>
                {exporting === 'pdf' ? 'Preparing PDF…' : 'Download PDF'}
              </button>
              <button type="button" className="link-button" disabled={Boolean(exporting)} onClick={() => exportAs('csv')}>
                {exporting === 'csv' ? 'Preparing CSV…' : 'Download CSV'}
              </button>
              <button type="button" className="link-button" onClick={copyText}>
                Copy the explanation
              </button>
              <button type="button" className="link-button" onClick={() => window.print()}>
                Print this page
              </button>
            </div>
            {copied === 'done' && (
              <p className="status" role="status">
                Copied to the clipboard.
              </p>
            )}
            {copied === 'blocked' && (
              <p className="status" role="status">
                Your browser did not allow copying. Select the text and copy it by hand.
              </p>
            )}
            {actionError && <ErrorBox message={actionError} />}
          </div>

          <div className="block no-print">
            <h2 className="margin-title">Keep going</h2>
            <div className="actions stack">
              <Link to={`/compare?a=${id}`}>Compare with another analysis</Link>
              <Link to="/new">Start another analysis</Link>
              {confirming ? (
                <span className="confirm">
                  Delete this analysis?{' '}
                  <button type="button" className="link-button" onClick={deleteThis}>
                    Yes, delete
                  </button>{' '}
                  <button type="button" className="link-button" onClick={() => setConfirming(false)}>
                    Keep it
                  </button>
                </span>
              ) : (
                <button type="button" className="link-button" onClick={() => setConfirming(true)}>
                  Delete this analysis
                </button>
              )}
            </div>
          </div>
        </aside>
      </div>
    </article>
  )
}
