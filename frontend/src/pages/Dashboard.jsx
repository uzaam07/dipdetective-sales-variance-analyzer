import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { usePrefs } from '../PrefsContext'
import { ErrorBox, Skeleton } from '../components/Status'
import { changeClass, longDate, signedCompact, signedMoney, signedPercent } from '../lib/format'
import { summarize } from '../lib/insights'
import useResource from '../lib/useResource'
import useSubmitLock from '../lib/useSubmitLock'
import useTitle from '../lib/useTitle'

const STEPS = [
  ['Add a sales file', 'Any CSV export with a date, a product, a quantity and a revenue column.'],
  ['Pick two periods', 'This month and last month, or any two stretches of dates you choose.'],
  ['Read the explanation', 'A few plain sentences on what changed, why, and what to check next.'],
]

export default function Dashboard() {
  useTitle('Start')
  const navigate = useNavigate()
  const { prefs } = usePrefs()
  const once = useSubmitLock()
  const recent = useResource('list', () => api.listAnalyses())
  const [sampling, setSampling] = useState(false)
  const [sampleError, setSampleError] = useState('')

  function trySample() {
    once(async () => {
      setSampling(true)
      setSampleError('')
      try {
        const analysis = await api.sample({ period: { preset: prefs.period }, currency: prefs.currency })
        navigate(`/analyses/${analysis.id}`)
      } catch (err) {
        setSampleError(err.message)
        setSampling(false)
      }
    })
  }

  const all = recent.data ? recent.data.items : []
  const items = all.slice(0, 3)
  const stats = summarize(all)
  const firstTime = !recent.loading && !recent.error && items.length === 0

  return (
    <div className="dash">
      <h1 className="page-title">Why did your sales move?</h1>
      <p className="lead">
        Upload a sales file. DipDetective compares two periods, finds the products, places and days behind the change,
        and explains it in plain words.
      </p>
      <div className="actions">
        <button type="button" className="button" onClick={trySample} disabled={sampling}>
          {sampling ? 'Reading the sample…' : 'Try it with sample data'}
        </button>
        <Link to="/new">Upload your own file</Link>
        <Link to="/help">How to prepare a file</Link>
      </div>
      {sampling && (
        <p className="status" role="status">
          Working out what changed in the sample sales…
        </p>
      )}
      {sampleError && <ErrorBox message={sampleError} />}

      <div className="dash-grid">
      <div>
      {firstTime && (
        <section className="block" aria-labelledby="how-title">
          <h2 id="how-title" className="section-title">
            How it works
          </h2>
          <ol className="steps">
            {STEPS.map(([title, text]) => (
              <li key={title}>
                <strong>{title}.</strong> {text}
              </li>
            ))}
          </ol>
          <p className="hint">
            The sample is a small shop with six products in three towns. It takes a few seconds and needs nothing from
            you.
          </p>
        </section>
      )}

      {!firstTime && (
        <section className="block" aria-labelledby="recent-title">
          <h2 id="recent-title" className="section-title">
            Recent analyses
          </h2>
          {recent.loading && <Skeleton label="Loading your analyses" />}
          {recent.error && !recent.data && <ErrorBox message={recent.error} onRetry={recent.reload} />}
          {items.length > 0 && (
            <>
              <ul className="rows">
                {items.map((item) => (
                  <li key={item.id}>
                    <Link to={`/analyses/${item.id}`}>{item.title}</Link>
                    <span className="muted">
                      <span className={changeClass(item.total_change)}>
                        {signedMoney(item.total_change, item.currency)}
                        {item.pct_change !== null && ` (${signedPercent(item.pct_change)})`}
                      </span>
                      , {longDate(item.created_at)}
                    </span>
                  </li>
                ))}
              </ul>
              <p>
                <Link to="/history">See all analyses</Link>
              </p>
            </>
          )}
        </section>
      )}

      </div>
      <aside className="dash-side" aria-label="Summary and shortcuts">
      {stats.total > 0 && (
        <section className="block" aria-labelledby="glance-title">
          <h2 id="glance-title" className="section-title">
            At a glance
          </h2>
          <dl className="stat-grid">
            <div>
              <dt>Analyses saved</dt>
              <dd>{stats.total}</dd>
            </div>
            <div>
              <dt>Sales fell in</dt>
              <dd className={stats.fell ? 'neg' : undefined}>{stats.fell}</dd>
            </div>
            <div>
              <dt>Sales rose in</dt>
              <dd className={stats.rose ? 'pos' : undefined}>{stats.rose}</dd>
            </div>
            <div>
              <dt>Biggest fall</dt>
              <dd className="neg">
                {stats.biggestFall ? (
                  <Link to={`/analyses/${stats.biggestFall.id}`} aria-label={`Open the analysis with the biggest fall, ${signedMoney(stats.biggestFall.total_change, stats.biggestFall.currency)}`}>
                    {signedCompact(stats.biggestFall.total_change, stats.biggestFall.currency)}
                  </Link>
                ) : (
                  <span className="muted">None</span>
                )}
              </dd>
            </div>
          </dl>
        </section>
      )}

      <section className="block" aria-labelledby="more-title">
        <h2 id="more-title" className="section-title">
          What you can do here
        </h2>
        <ul className="rows">
          <li>
            <Link to="/new">Start a new analysis</Link>
            <span className="about">Upload a sales file and pick the two periods to compare.</span>
          </li>
          <li>
            <Link to="/compare">Compare two analyses</Link>
            <span className="about">See which products keep moving the same way.</span>
          </li>
          <li>
            <Link to="/help">Prepare your file</Link>
            <span className="about">Columns, date and money formats, and a CSV to copy.</span>
          </li>
          <li>
            <Link to="/data">Your data</Link>
            <span className="about">What is kept, for how long, and how to remove it.</span>
          </li>
        </ul>
      </section>
      </aside>
      </div>
    </div>
  )
}
