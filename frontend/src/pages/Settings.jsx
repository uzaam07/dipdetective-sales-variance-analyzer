import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { useAuth } from '../AuthContext'
import TextField from '../components/TextField'
import { usePrefs } from '../PrefsContext'
import { useUi } from '../UiContext'
import { CURRENCIES } from '../lib/format'
import useSubmitLock from '../lib/useSubmitLock'
import useTitle from '../lib/useTitle'

const THEMES = [
  ['system', 'Match device'],
  ['light', 'Light'],
  ['dark', 'Dark'],
]
const PERIODS = [
  ['month', 'This month and last month'],
  ['week', 'This week and last week'],
  ['year', 'This month and the same period last year'],
]
const SIZES = [
  ['normal', 'Normal'],
  ['large', 'Large'],
  ['larger', 'Larger'],
]
const DENSITY = [
  ['comfortable', 'Comfortable'],
  ['compact', 'Compact'],
]
const MOTION = [
  ['system', 'Follow device'],
  ['reduce', 'Reduce'],
]
const SIDEBAR = [
  ['open', 'Shown'],
  ['hidden', 'Hidden'],
]

// A row of joined buttons, one of which is pressed. Same idea as a radio group, drawn as a control.
function Segmented({ labelId, options, value, onPick }) {
  return (
    <div className="segmented" role="group" aria-labelledby={labelId}>
      {options.map(([key, text]) => (
        <button key={key} type="button" aria-pressed={value === key} onClick={() => onPick(key)}>
          {text}
        </button>
      ))}
    </div>
  )
}

export default function Settings() {
  useTitle('Settings')
  const navigate = useNavigate()
  const { hash } = useLocation()
  const { prefs, update } = usePrefs()
  const { ui, set } = useUi()
  const { user, adopt, logout } = useAuth()
  const once = useSubmitLock()
  const [note, setNote] = useState('')
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [pwErrors, setPwErrors] = useState({})
  const [pwNote, setPwNote] = useState('')
  const [pwFail, setPwFail] = useState('')
  const [everywhereNote, setEverywhereNote] = useState('')
  const [exportNote, setExportNote] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [deletePassword, setDeletePassword] = useState('')
  const [understood, setUnderstood] = useState(false)
  const [deleteErrors, setDeleteErrors] = useState({})
  const [deleteFail, setDeleteFail] = useState('')

  // A link such as /settings#delete lands on that section. Moving inside the page already works without this.
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
  }, [hash])

  async function change(patch) {
    setNote('')
    const saved = await update(patch)
    setNote(saved ? 'Saved.' : 'Saved on this device. We could not reach the server, so it is not on your account yet.')
  }

  async function onPassword(event) {
    event.preventDefault()
    const found = {}
    if (!current) found.current = 'Enter your current password.'
    if (next.length < 8 || !/[A-Za-z]/.test(next) || !/\d/.test(next)) {
      found.next = 'Use at least 8 characters, with at least one letter and one number.'
    }
    setPwErrors(found)
    setPwNote('')
    setPwFail('')
    if (Object.keys(found).length) return
    await once(async () => {
      try {
        adopt(await api.changePassword(current, next)) // this device stays signed in, every other one is signed out
        setCurrent('')
        setNext('')
        setPwNote('Password changed. Every other device has been signed out.')
      } catch (err) {
        setPwFail(err.message)
      }
    })
  }

  function everywhere() {
    once(async () => {
      setEverywhereNote('')
      try {
        await api.signOutEverywhere()
        await logout()
        navigate('/signed-out', { replace: true })
      } catch (err) {
        setEverywhereNote(err.message)
      }
    })
  }

  function downloadData() {
    once(async () => {
      setExportNote('')
      try {
        await api.exportData()
        setExportNote('Your file has been downloaded.')
      } catch (err) {
        setExportNote(err.message)
      }
    })
  }

  async function onDelete(event) {
    event.preventDefault()
    const found = {}
    if (!deletePassword) found.password = 'Enter your password to confirm.'
    if (!understood) found.understood = 'Tick the box to confirm.'
    setDeleteErrors(found)
    setDeleteFail('')
    if (Object.keys(found).length) return
    await once(async () => {
      try {
        await api.deleteAccount(deletePassword)
        await logout()
        navigate('/account-deleted', { replace: true })
      } catch (err) {
        setDeleteFail(err.message)
      }
    })
  }

  return (
    <div className="settings">
      <nav className="subnav no-print" aria-label="Settings sections">
        <a href="#appearance">Appearance</a>
        <a href="#analysis">Analysis</a>
        <a href="#account">Account</a>
        <a href="#data">Your data</a>
        <a href="#devices">Devices</a>
        <a href="#delete">Delete account</a>
      </nav>

      <div>
        <h1 className="page-title">Settings</h1>
        <p className="lead">Account settings are still here after you sign out and back in. Display settings stay on this device.</p>
        <p className="status" role="status">
          {note}
        </p>

        <section id="appearance" className="setting" aria-labelledby="appearance-title">
          <h2 id="appearance-title">Appearance</h2>
          <p className="setting-help">The colour theme is saved to your account. The rest are saved on this device only.</p>
          <div className="setting-row">
            <div>
              <p className="label" id="row-theme">
                Colour theme
              </p>
              <p>Match device follows light or dark from your system.</p>
            </div>
            <Segmented labelId="row-theme" options={THEMES} value={prefs.theme} onPick={(v) => change({ theme: v })} />
          </div>
          <div className="setting-row">
            <div>
              <p className="label" id="row-size">
                Text size
              </p>
              <p>Makes every word and figure larger.</p>
            </div>
            <Segmented labelId="row-size" options={SIZES} value={ui.text} onPick={(v) => set({ text: v })} />
          </div>
          <div className="setting-row">
            <div>
              <p className="label" id="row-density">
                Spacing in tables and lists
              </p>
              <p>Compact fits more rows on the screen.</p>
            </div>
            <Segmented labelId="row-density" options={DENSITY} value={ui.density} onPick={(v) => set({ density: v })} />
          </div>
          <div className="setting-row">
            <div>
              <p className="label" id="row-motion">
                Movement
              </p>
              <p>Reduce stops the small hover and press effects.</p>
            </div>
            <Segmented labelId="row-motion" options={MOTION} value={ui.motion} onPick={(v) => set({ motion: v })} />
          </div>
          <div className="setting-row">
            <div>
              <p className="label" id="row-sidebar">
                Sidebar
              </p>
              <p>You can also hide it with the button at the bottom of the sidebar.</p>
            </div>
            <Segmented labelId="row-sidebar" options={SIDEBAR} value={ui.sidebar} onPick={(v) => set({ sidebar: v })} />
          </div>
        </section>

        <section id="analysis" className="setting" aria-labelledby="analysis-title">
          <h2 id="analysis-title">Analysis</h2>
          <p className="setting-help">Used when you start a new analysis or try the sample.</p>
          <div className="setting-row">
            <div>
              <label className="label" htmlFor="pref-currency">
                Currency for new explanations
              </label>
            </div>
            <select id="pref-currency" value={prefs.currency} onChange={(e) => change({ currency: e.target.value })}>
              {CURRENCIES.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>
          <div className="setting-row">
            <div>
              <label className="label" htmlFor="pref-period">
                Usual comparison
              </label>
            </div>
            <select id="pref-period" value={prefs.period} onChange={(e) => change({ period: e.target.value })}>
              {PERIODS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
        </section>

        <section id="account" className="setting" aria-labelledby="account-title">
          <h2 id="account-title">Account</h2>
          <p className="setting-help">
            Signed in as <strong>{user.email}</strong>. <Link to="/data">See what is kept about you</Link>.
          </p>
          <form onSubmit={onPassword} noValidate>
            <TextField id="current-password" label="Current password" type="password" reveal maxLength={200}
              autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} error={pwErrors.current} />
            <TextField id="new-password" label="New password" type="password" maxLength={72} autoComplete="new-password"
              hint="At least 8 characters, with a letter and a number." value={next} onChange={(e) => setNext(e.target.value)} error={pwErrors.next} />
            {pwFail && (
              <p className="form-error" role="alert">
                {pwFail}
              </p>
            )}
            <button type="submit" className="button">
              Change password
            </button>
            <p className="status" role="status">
              {pwNote}
            </p>
          </form>
        </section>

        <section id="data" className="setting" aria-labelledby="data-title">
          <h2 id="data-title">Your data</h2>
          <p className="setting-help">
            Download your account details, settings, saved analyses and sign-in record as one file. Sales files are not kept after an analysis, so they are not in it.
          </p>
          <button type="button" className="button quiet" onClick={downloadData}>
            Download my data
          </button>
          <p className="status" role="status">
            {exportNote}
          </p>
        </section>

        <section id="devices" className="setting" aria-labelledby="devices-title">
          <h2 id="devices-title">Devices</h2>
          <p className="setting-help">Lost a phone or used a shared computer? This signs you out on every device, including this one.</p>
          <button type="button" className="button quiet" onClick={everywhere}>
            Sign out everywhere
          </button>
          {everywhereNote && (
            <p className="form-error" role="alert">
              {everywhereNote}
            </p>
          )}
        </section>

        <section id="delete" className="setting" aria-labelledby="delete-title">
          <h2 id="delete-title">Delete account</h2>
          <p className="setting-help">
            This removes your account, your settings and every saved analysis. It cannot be undone. Sign-in records are kept for up to 180 days, without your email address. Download your data first if you want a copy.
          </p>
          {!deleting ? (
            <button type="button" className="button danger" onClick={() => setDeleting(true)}>
              Delete my account
            </button>
          ) : (
            <form onSubmit={onDelete} noValidate>
              <TextField id="delete-password" label="Your password" type="password" reveal maxLength={200}
                autoComplete="current-password" value={deletePassword} onChange={(e) => setDeletePassword(e.target.value)} error={deleteErrors.password} />
              <label className="choice">
                <input type="checkbox" checked={understood} onChange={(e) => setUnderstood(e.target.checked)} aria-invalid={Boolean(deleteErrors.understood)} />
                <span>I understand that my analyses will be deleted and this cannot be undone.</span>
              </label>
              {deleteErrors.understood && <p className="field-error">{deleteErrors.understood}</p>}
              {deleteFail && (
                <p className="form-error" role="alert">
                  {deleteFail}
                </p>
              )}
              <div className="actions">
                <button type="submit" className="button danger">
                  Delete for good
                </button>
                <button type="button" className="link-button" onClick={() => { setDeleting(false); setDeletePassword(''); setUnderstood(false); setDeleteErrors({}); setDeleteFail('') }}>
                  Keep my account
                </button>
              </div>
            </form>
          )}
        </section>
      </div>
    </div>
  )
}
