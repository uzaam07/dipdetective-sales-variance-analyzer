import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { usePrefs } from '../PrefsContext'
import { api } from '../api/client'
import DataTable from '../components/DataTable'
import { ErrorBox, Loading } from '../components/Status'
import { CURRENCIES } from '../lib/format'
import useSubmitLock from '../lib/useSubmitLock'
import useTitle from '../lib/useTitle'

const ROLES = [
  { key: 'date', label: 'Date', required: true },
  { key: 'product', label: 'Product', required: true },
  { key: 'region', label: 'Location, store or region (optional)', required: false },
  { key: 'quantity', label: 'Quantity sold', required: true },
  { key: 'revenue', label: 'Revenue', required: true },
  { key: 'price', label: 'Unit price (optional)', required: false },
]

const PRESETS = [
  { value: 'month', label: 'This month compared with last month' },
  { value: 'week', label: 'This week compared with last week' },
  { value: 'year', label: 'This month compared with the same period last year' },
  { value: 'custom', label: 'Pick my own dates' },
]

const EMPTY_DATES = { current_start: '', current_end: '', previous_start: '', previous_end: '' }

export default function NewAnalysis() {
  useTitle('New analysis')
  const navigate = useNavigate()
  const { prefs } = usePrefs()
  const once = useSubmitLock()
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [info, setInfo] = useState(null)
  const [mapping, setMapping] = useState({})
  const [preset, setPreset] = useState(prefs.period)
  const [dates, setDates] = useState(EMPTY_DATES)
  const [currency, setCurrency] = useState(prefs.currency)
  const [problems, setProblems] = useState([])
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState('')
  const [sampling, setSampling] = useState(false)

  async function onUpload(event) {
    event.preventDefault()
    if (!file) {
      setUploadError('Choose a CSV file first.')
      return
    }
    if (!file.name.toLowerCase().endsWith('.csv')) {
      setUploadError('Only .csv files can be used. Export your sales as CSV and try again.')
      return
    }
    if (file.size > 10 * 1024 * 1024) {
      setUploadError('That file is larger than 10 MB. Remove old rows or split it and try again.')
      return
    }
    await once(async () => {
      setUploading(true)
      setUploadError('')
      setInfo(null)
      try {
        const data = await api.upload(file)
        setInfo(data)
        setMapping(Object.fromEntries(ROLES.map((r) => [r.key, data.detected[r.key] || ''])))
        setProblems([])
        setRunError('')
      } catch (err) {
        setUploadError(err.message)
      }
      setUploading(false)
    })
  }

  function onSample() {
    once(async () => {
      setSampling(true)
      setUploadError('')
      try {
        const analysis = await api.sample({ period: { preset: prefs.period }, currency: prefs.currency })
        navigate(`/analyses/${analysis.id}`)
      } catch (err) {
        setUploadError(err.message)
        setSampling(false)
      }
    })
  }

  function validate() {
    const found = []
    const missing = ROLES.filter((r) => r.required && !mapping[r.key]).map((r) => r.label.toLowerCase())
    if (missing.length) found.push(`Choose a column for: ${missing.join(', ')}.`)
    const chosen = Object.values(mapping).filter(Boolean)
    if (new Set(chosen).size !== chosen.length) found.push('Each column can only be used once. Check your choices.')
    if (preset === 'custom') {
      if (Object.values(dates).some((d) => !d)) found.push('Fill in all four dates for your own comparison.')
      else if (dates.current_start > dates.current_end || dates.previous_start > dates.previous_end) {
        found.push('Each period must start on or before the day it ends.')
      } else if (!(dates.current_end < dates.previous_start || dates.previous_end < dates.current_start)) {
        found.push('The two periods overlap. Pick dates that do not overlap.')
      }
    }
    return found
  }

  async function onRun(event) {
    event.preventDefault()
    const found = validate()
    setProblems(found)
    setRunError('')
    if (found.length) return
    const period = preset === 'custom' ? { preset, ...dates } : { preset }
    const columns = Object.fromEntries(ROLES.map((r) => [r.key, mapping[r.key] || null]))
    await once(async () => {
      setRunning(true)
      try {
        const analysis = await api.createAnalysis({ upload_id: info.upload_id, mapping: columns, period, currency })
        navigate(`/analyses/${analysis.id}`)
      } catch (err) {
        setRunError(err.message)
        setRunning(false)
      }
    })
  }

  const previewRows = info ? info.preview : []
  const previewColumns = info ? info.columns.map((c) => ({ key: c, label: c })) : []

  return (
    <div className="narrow">
      <h1 className="page-title">New analysis</h1>

      <form onSubmit={onUpload} className="block" aria-busy={uploading}>
        <div className="field">
          <label htmlFor="file">Sales file (CSV, up to 10 MB)</label>
          <p id="file-hint" className="hint">
            Export it from your billing or accounting software. It needs a date, a product, a quantity and a revenue
            column.
          </p>
          <input
            id="file"
            type="file"
            accept=".csv,text/csv"
            aria-describedby="file-hint"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
        </div>
        <ul className="notes">
          <li>One row per sale, or per product per day. A header row on top.</li>
          <li>Dates like 2026-10-05 or 05/10/2026. Amounts can include ₹ and commas.</li>
          <li>
            Not sure what it looks like? <a href="/sales_sample.csv" download>Download a sample CSV</a>.
          </li>
        </ul>
        <div className="actions">
          <button type="submit" className="button" disabled={uploading || sampling}>
            {uploading ? 'Reading the file…' : 'Read the file'}
          </button>
          <button type="button" className="link-button" onClick={onSample} disabled={uploading || sampling}>
            {sampling ? 'Reading the sample…' : 'Use the sample data instead'}
          </button>
        </div>
        {(uploading || sampling) && <Loading>{sampling ? 'Working out what changed…' : 'Reading your file…'}</Loading>}
        {uploadError && <ErrorBox message={uploadError} />}
      </form>

      {info && (
        <form onSubmit={onRun} noValidate aria-busy={running}>
          <section className="block" aria-labelledby="check-title">
            <h2 id="check-title" className="section-title">
              Check the columns
            </h2>
            <p>
              {info.filename} has {info.row_count.toLocaleString('en-IN')} rows. Here are the first few. Match each
              kind of information to the right column.
            </p>
            {info.warnings.length > 0 && (
              <ul className="notes">
                {info.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            )}
            <DataTable caption="First rows of your file" columns={previewColumns} rows={previewRows} />
            <div className="grid-fields">
              {ROLES.map((r) => (
                <div className="field" key={r.key}>
                  <label htmlFor={`map-${r.key}`}>{r.label}</label>
                  <select
                    id={`map-${r.key}`}
                    value={mapping[r.key] || ''}
                    onChange={(e) => setMapping((m) => ({ ...m, [r.key]: e.target.value }))}
                  >
                    <option value="">{r.required ? 'Choose a column' : 'None'}</option>
                    {info.columns.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </section>

          <section className="block" aria-labelledby="period-title">
            <h2 id="period-title" className="section-title">
              Pick what to compare
            </h2>
            <fieldset>
              <legend>Periods</legend>
              <p className="hint">“This month” and “this week” count from the date of your latest sale.</p>
              {PRESETS.map((p) => (
                <label className="choice" key={p.value}>
                  <input type="radio" name="preset" value={p.value} checked={preset === p.value} onChange={() => setPreset(p.value)} />
                  {p.label}
                </label>
              ))}
            </fieldset>
            {preset === 'custom' && (
              <div className="grid-fields">
                {[
                  ['current_start', 'Current period starts'],
                  ['current_end', 'Current period ends'],
                  ['previous_start', 'Earlier period starts'],
                  ['previous_end', 'Earlier period ends'],
                ].map(([key, label]) => (
                  <div className="field" key={key}>
                    <label htmlFor={`d-${key}`}>{label}</label>
                    <input
                      id={`d-${key}`}
                      type="date"
                      value={dates[key]}
                      onChange={(e) => setDates((d) => ({ ...d, [key]: e.target.value }))}
                    />
                  </div>
                ))}
              </div>
            )}
            <div className="field narrow-field">
              <label htmlFor="currency">Currency for the explanation</label>
              <select id="currency" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                {CURRENCIES.map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          </section>

          {problems.length > 0 && (
            <div className="error-box" role="alert">
              <ul>
                {problems.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </div>
          )}
          {runError && <ErrorBox message={runError} />}
          <button type="submit" className="button" disabled={running}>
            {running ? 'Working it out…' : 'Find out why'}
          </button>
          {running && <Loading>Comparing the two periods…</Loading>}
        </form>
      )}
    </div>
  )
}
