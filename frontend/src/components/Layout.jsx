import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../AuthContext'
import { usePrefs } from '../PrefsContext'
import { useUi } from '../UiContext'
import useSubmitLock from '../lib/useSubmitLock'
import useWide from '../lib/useWide'
import Icon, { Mark } from './Icon'

const THEMES = ['system', 'light', 'dark']
const THEME_LABEL = { system: 'Match device', light: 'Light', dark: 'Dark' }

// [path, label, icon]. Rules between the groups, no headings: eight places do not need a hierarchy.
const WORK = [
  ['/', 'Start', 'home'],
  ['/new', 'New analysis', 'plus'],
  ['/history', 'History', 'history'],
  ['/compare', 'Compare', 'compare'],
]
const LEARN = [
  ['/help', 'Help', 'help'],
  ['/data', 'Your data', 'lock'],
]

export default function Layout() {
  const { user, logout } = useAuth()
  const { prefs, update } = usePrefs()
  const { ui, set } = useUi()
  const navigate = useNavigate()
  const once = useSubmitLock()
  const wide = useWide()
  const [drawer, setDrawer] = useState(false)
  const toggleRef = useRef(null)
  const hideRef = useRef(null)
  const closeRef = useRef(null)
  const hidden = ui.sidebar === 'hidden'
  const account = [['/settings', 'Settings', 'settings'], ...(user.is_admin ? [['/admin', 'Admin', 'shield']] : [])]

  // Escape closes the phone drawer. The listener exists only while the drawer is open.
  useEffect(() => {
    if (!drawer) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape') setDrawer(false)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [drawer])

  function hideSidebar() {
    set({ sidebar: 'hidden' })
    setTimeout(() => toggleRef.current?.focus(), 0)
  }

  function showSidebar() {
    if (wide) {
      set({ sidebar: 'open' })
      setTimeout(() => hideRef.current?.focus(), 0)
    } else {
      setDrawer(true)
      setTimeout(() => closeRef.current?.focus(), 0)
    }
  }

  function closeDrawer() {
    setDrawer(false)
    toggleRef.current?.focus()
  }

  function nextTheme() {
    update({ theme: THEMES[(THEMES.indexOf(prefs.theme) + 1) % THEMES.length] })
  }

  function signOut() {
    once(async () => {
      await logout()
      navigate('/signed-out', { replace: true })
    })
  }

  function group(items) {
    return (
      <ul className="nav-list">
        {items.map(([to, label, icon]) => (
          <li key={to}>
            <NavLink to={to} end={to === '/'}>
              <Icon name={icon} />
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    )
  }

  return (
    <div className="app" data-sidebar={hidden ? 'hidden' : 'open'} data-drawer={drawer ? 'open' : 'closed'}>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside id="sidebar" className="sidebar" aria-label="Sidebar">
        <div className="sidebar-head">
          <Link to="/" className="brand">
            <Mark />
            DipDetective
          </Link>
          <button type="button" className="icon-button sidebar-close" ref={closeRef} onClick={closeDrawer} aria-label="Close menu">
            <Icon name="close" />
          </button>
        </div>
        <nav aria-label="Main" onClick={(e) => e.target.closest('a') && setDrawer(false)}>
          {group(WORK)}
          {group(LEARN)}
          {group(account)}
        </nav>
        <div className="sidebar-foot">
          <p className="account-email">{user.email}</p>
          <button type="button" className="side-button" onClick={nextTheme} aria-label={`Colour theme: ${THEME_LABEL[prefs.theme]}. Press to change.`}>
            <Icon name="theme" />
            Theme: {THEME_LABEL[prefs.theme]}
          </button>
          <button type="button" className="side-button sidebar-hide" ref={hideRef} onClick={hideSidebar} aria-controls="sidebar" aria-expanded={!hidden}>
            <Icon name="panel" />
            Hide sidebar
          </button>
          <button type="button" className="side-button" onClick={signOut}>
            <Icon name="signout" />
            Sign out
          </button>
        </div>
      </aside>
      <div className="scrim" onClick={closeDrawer} aria-hidden="true" />
      <div className="workspace">
        <header className="topbar">
          <button
            type="button"
            className="icon-button topbar-toggle"
            ref={toggleRef}
            onClick={showSidebar}
            aria-controls="sidebar"
            aria-expanded={wide ? !hidden : drawer}
          >
            <Icon name={wide ? 'panel' : 'menu'} />
            {wide ? 'Show sidebar' : 'Menu'}
          </button>
          <Link to="/new" className="button topbar-action">
            <Icon name="plus" />
            New analysis
          </Link>
        </header>
        <main id="main" tabIndex={-1} className="main">
          <div className="page">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
