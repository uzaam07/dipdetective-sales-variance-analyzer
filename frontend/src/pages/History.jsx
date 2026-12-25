import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { Empty, ErrorBox, Skeleton } from '../components/Status'
import { changeClass, longDate, signedMoney, signedPercent } from '../lib/format'
import { arrange, SORTS } from '../lib/insights'
import useResource from '../lib/useResource'
import useSubmitLock from '../lib/useSubmitLock'
import useTitle from '../lib/useTitle'

const SHOW = [
  ['all', 'All'],
  ['fell', 'Falls'],
  ['rose', 'Rises'],
]

export default function History() {
  useTitle('History')
  const navigate = useNavigate()
  const once = useSubmitLock()
  const list = useResource('list', () => api.listAnalyses())
  const [removed, setRemoved] = useState([])
  const [confirmId, setConfirmId] = useState(null)
  const [rowError, setRowError] = useState('')
  const [query, setQuery] = useState('')
  const [show, setShow] = useState('all')
  const [sort, setSort] = useState('newest')
  const [picked, setPicked] = useState([])
  const [preparing, setPreparing] = useState('')

  // Optimistic: the row disappears at once, and comes back with a message if the server says no.
  // The row is gone, so it cannot be tapped twice.
  async function remove(id) {
    setRemoved((r) => [...r, id])
    setPicked((p) => p.filter((x) => x !== id))
    setConfirmId(null)
    setRowError('')
    try {
      await api.deleteAnalysis(id)
    } catch (err) {
      setRemoved((r) => r.filter((x) => x !== id))
      setRowError(err.message)
    }
  }

  function download(id, format) {
    once(async () => {
      setPreparing(`${id}:${format}`)
      setRowError('')
      try {
        await api.download(id, format)
      } catch (err) {
        setRowError(err.message)
      }
      setPreparing('')
    })
  }

  // At most two can be ticked. Ticking a third drops the oldest tick.
  function togglePick(id) {
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id].slice(-2)))
  }

  function clearFilters() {
    setQuery('')
    setShow('all')
    setSort('newest')
  }

  const everything = (list.data ? list.data.items : []).filter((i) => !removed.includes(i.id))
  const items = arrange(everything, { query, show, sort })
  const canCompare = everything.length >= 2
  const filtered = query.trim() !== '' || show !== 'all'

  return (
    <div className="narrow wide-list">
      <h1 className="page-title">Past analyses</h1>
      {list.loading && <Skeleton label="Loading your analyses" />}
      {list.error && <ErrorBox message={list.error} onRetry={list.reload} />}
      {rowError && <ErrorBox message={rowError} />}
      {!list.loading && list.data && everything.length === 0 && (
        <Empty title="No analyses yet">
          <p>
            <Link to="/new">Start a new analysis</Link>, or go to the start page and try the sample data.
          </p>
        </Empty>
      )}

      {everything.length > 0 && (
        <>
          <div className="toolbar">
            <div className="field">
              <label htmlFor="history-search">Search by name</label>
              <input
                id="history-search"
                type="search"
                value={query}
                maxLength={100}
                autoComplete="off"
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="history-sort">Sort by</label>
              <select id="history-sort" value={sort} onChange={(e) => setSort(e.target.value)}>
                {SORTS.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <span className="label" id="history-show-label">
                Show
              </span>
              <div className="segmented" role="group" aria-labelledby="history-show-label">
                {SHOW.map(([value, label]) => (
                  <button key={value} type="button" aria-pressed={show === value} onClick={() => setShow(value)}>
                    {label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <p className="status" role="status">
            {filtered ? `Showing ${items.length} of ${everything.length} analyses.` : `${everything.length} saved ${everything.length === 1 ? 'analysis' : 'analyses'}.`}
          </p>

          {canCompare && (
            <div className="compare-bar">
              <p className="hint">
                {picked.length === 2
                  ? 'Two selected. Compare them side by side.'
                  : picked.length === 1
                    ? 'Tick one more to compare.'
                    : 'Tick two analyses to compare them side by side.'}
              </p>
              <button
                type="button"
                className="button quiet"
                disabled={picked.length !== 2}
                onClick={() => navigate(`/compare?a=${picked[0]}&b=${picked[1]}`)}
              >
                Compare selected
              </button>
            </div>
          )}
        </>
      )}

      {everything.length > 0 && items.length === 0 && (
        <Empty title="No analyses match">
          <p>Try a different word, or clear the filters.</p>
          <p>
            <button type="button" className="link-button" onClick={clearFilters}>
              Clear filters
            </button>
          </p>
        </Empty>
      )}

      {items.length > 0 && (
        <ul className="rows history">
          {items.map((item) => (
            <li key={item.id}>
              {canCompare ? (
                <label className="row-check">
                  <input type="checkbox" aria-label={`Select ${item.title} to compare`} checked={picked.includes(item.id)} onChange={() => togglePick(item.id)} />
                </label>
              ) : (
                <span aria-hidden="true" />
              )}
              <div className="row-main">
                <Link to={`/analyses/${item.id}`}>{item.title}</Link>
                <p className="muted">
                  <span className={changeClass(item.total_change)}>
                    {signedMoney(item.total_change, item.currency)}
                    {item.pct_change !== null && ` (${signedPercent(item.pct_change)})`}
                  </span>
                  , {longDate(item.created_at)}
                </p>
              </div>
              {confirmId === item.id ? (
                <span className="confirm">
                  Delete this analysis?{' '}
                  <button type="button" className="link-button" onClick={() => remove(item.id)}>
                    Yes, delete
                  </button>{' '}
                  <button type="button" className="link-button" onClick={() => setConfirmId(null)}>
                    Keep it
                  </button>
                </span>
              ) : (
                <span className="row-actions">
                  <button
                    type="button"
                    className="link-button"
                    disabled={Boolean(preparing)}
                    aria-label={`Download PDF of ${item.title}`}
                    onClick={() => download(item.id, 'pdf')}
                  >
                    {preparing === `${item.id}:pdf` ? 'Preparing…' : 'PDF'}
                  </button>
                  <button
                    type="button"
                    className="link-button"
                    disabled={Boolean(preparing)}
                    aria-label={`Download CSV of ${item.title}`}
                    onClick={() => download(item.id, 'csv')}
                  >
                    {preparing === `${item.id}:csv` ? 'Preparing…' : 'CSV'}
                  </button>
                  <button type="button" className="link-button" aria-label={`Delete ${item.title}`} onClick={() => setConfirmId(item.id)}>
                    Delete
                  </button>
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
