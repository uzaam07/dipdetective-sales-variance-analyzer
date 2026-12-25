import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import DataTable from '../components/DataTable'
import { Empty, ErrorBox, Skeleton } from '../components/Status'
import { changeClass, changeWord, longDate, money, signedMoney, signedPercent } from '../lib/format'
import { joinProducts, readPair } from '../lib/insights'
import useResource from '../lib/useResource'
import useTitle from '../lib/useTitle'

const SPREAD = {
  concentrated: 'Concentrated',
  moderate: 'Moderately concentrated',
  broad: 'Broad',
  not_applicable: 'No overall change',
}

function Signed({ value, currency }) {
  return <span className={changeClass(value)}>{signedMoney(value, currency)}</span>
}

function names(rows) {
  const shown = rows.slice(0, 6).map((r) => r.name)
  return rows.length > 6 ? `${shown.join(', ')} and ${rows.length - 6} more` : shown.join(', ')
}

// Both analyses are loaded here, so the hooks always have an id to work with.
function Comparison({ idA, idB }) {
  const first = useResource(`analysis:${idA}`, () => api.getAnalysis(idA))
  const second = useResource(`analysis:${idB}`, () => api.getAnalysis(idB))

  if (first.loading || second.loading) return <Skeleton variant="result" label="Loading both analyses" />
  if (!first.data || !second.data) {
    return (
      <ErrorBox
        message={first.error || second.error || 'One of the analyses could not be loaded.'}
        onRetry={() => {
          first.reload()
          second.reload()
        }}
      />
    )
  }

  const A = first.data
  const B = second.data
  const sameCurrency = A.currency === B.currency
  const rows = sameCurrency ? joinProducts(A, B) : []
  const fellInBoth = rows.filter((r) => r.a !== null && r.b !== null && r.a < 0 && r.b < 0)
  const roseInBoth = rows.filter((r) => r.a !== null && r.b !== null && r.a > 0 && r.b > 0)
  const cause = (x) => (x.drivers && x.drivers[0] ? `${x.drivers[0].name}, ${signedMoney(x.drivers[0].change, x.currency)}` : 'None')

  const figures = [
    ['Analysis', (x, id) => <Link to={`/analyses/${id}`}>{x.title}</Link>],
    ['Compared', (x) => `${x.periods.current.label} with ${x.periods.previous.label}`],
    ['Revenue now', (x) => money(x.totals.revenue_current, x.currency)],
    ['Revenue earlier', (x) => money(x.totals.revenue_previous, x.currency)],
    [
      'Change',
      (x) => (
        <span className={changeClass(x.totals.total_change)}>
          {signedMoney(x.totals.total_change, x.currency)}
          {x.totals.pct_change !== null && ` (${signedPercent(x.totals.pct_change)})`}{' '}
          <span className="word">{changeWord(x.totals.total_change)}</span>
        </span>
      ),
    ],
    ['How it is spread', (x) => SPREAD[x.concentration.label] || ''],
    ['Biggest cause', (x) => cause(x)],
  ]

  const productColumns = [
    { key: 'name', label: 'Product' },
    { key: 'a', label: 'Change in first', numeric: true, render: (r) => (r.a === null ? 'No sales' : <Signed value={r.a} currency={A.currency} />) },
    { key: 'b', label: 'Change in second', numeric: true, render: (r) => (r.b === null ? 'No sales' : <Signed value={r.b} currency={B.currency} />) },
  ]

  return (
    <div className="fade-in">
      <section className="block" aria-labelledby="figures-title">
        <h2 id="figures-title" className="section-title">
          Key figures
        </h2>
        <div className="table-scroll" role="region" aria-label="Key figures side by side" tabIndex={0}>
          <table className="compare-table stackable" role="table">
            <caption className="visually-hidden">Key figures of the two analyses side by side</caption>
            <thead role="rowgroup">
              <tr role="row">
                <th scope="col" role="columnheader">
                  Figure
                </th>
                <th scope="col" role="columnheader">
                  First analysis
                </th>
                <th scope="col" role="columnheader">
                  Second analysis
                </th>
              </tr>
            </thead>
            <tbody role="rowgroup">
              {figures.map(([label, show]) => (
                <tr key={label} role="row">
                  <th scope="row" role="rowheader">
                    {label}
                  </th>
                  <td role="cell" data-label="First analysis">
                    {show(A, idA)}
                  </td>
                  <td role="cell" data-label="Second analysis">
                    {show(B, idB)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="block" aria-labelledby="products-title">
        <h2 id="products-title" className="section-title">
          Products in both
        </h2>
        {!sameCurrency && (
          <p className="notice">
            These two analyses use different currencies, so their products are not placed side by side. Open each one to
            read its own figures.
          </p>
        )}
        {sameCurrency && (
          <>
            {fellInBoth.length > 0 && <p className="finding neg-note">Fell in both: {names(fellInBoth)}.</p>}
            {roseInBoth.length > 0 && <p className="finding pos-note">Rose in both: {names(roseInBoth)}.</p>}
            <DataTable caption="Change in revenue by product, in both analyses" columns={productColumns} rows={rows} initialRows={10} />
            <p className="hint">No sales means the product was not sold in that analysis.</p>
          </>
        )}
      </section>
    </div>
  )
}

export default function Compare() {
  useTitle('Compare analyses')
  const location = useLocation()
  const navigate = useNavigate()
  const { a, b } = readPair(location.search)
  const list = useResource('list', () => api.listAnalyses())
  const items = list.data ? list.data.items : []

  function go(next) {
    const query = new URLSearchParams()
    if (next.a) query.set('a', next.a)
    if (next.b) query.set('b', next.b)
    const text = query.toString()
    navigate(text ? `/compare?${text}` : '/compare', { replace: true })
  }

  const label = (item) => `${item.title} (${longDate(item.created_at)})`

  return (
    <div className="wide-list narrow">
      <h1 className="page-title">Compare two analyses</h1>
      <p className="lead">Put two saved analyses side by side to see what changed between them, and which products keep moving the same way.</p>

      {list.loading && <Skeleton label="Loading your analyses" />}
      {list.error && !list.data && <ErrorBox message={list.error} onRetry={list.reload} />}

      {list.data && items.length < 2 && (
        <Empty title="You need two saved analyses">
          <p>
            <Link to="/new">Start a new analysis</Link>, or try the sample from the <Link to="/">start page</Link>, then come back.
          </p>
        </Empty>
      )}

      {items.length >= 2 && (
        <div className="toolbar">
          <div className="field">
            <label htmlFor="compare-a">First analysis</label>
            <select id="compare-a" value={a} onChange={(e) => go({ a: e.target.value, b })}>
              <option value="">Choose an analysis</option>
              {items.map((item) => (
                <option key={item.id} value={String(item.id)}>
                  {label(item)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="compare-b">Second analysis</label>
            <select id="compare-b" value={b} onChange={(e) => go({ a, b: e.target.value })}>
              <option value="">Choose an analysis</option>
              {items.map((item) => (
                <option key={item.id} value={String(item.id)}>
                  {label(item)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <span className="label" aria-hidden="true">
              &nbsp;
            </span>
            <button type="button" className="button quiet" disabled={!a && !b} onClick={() => go({ a: b, b: a })}>
              Swap them
            </button>
          </div>
        </div>
      )}

      {items.length >= 2 && a && b && a === b && (
        <p className="notice" role="status">
          Choose two different analyses to compare.
        </p>
      )}
      {items.length >= 2 && (!a || !b) && (
        <p className="hint" role="status">
          Choose both analyses to see them side by side.
        </p>
      )}
      {items.length >= 2 && a && b && a !== b && <Comparison key={`${a}-${b}`} idA={a} idB={b} />}
    </div>
  )
}
