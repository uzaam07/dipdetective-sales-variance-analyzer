import { useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../AuthContext'
import AuthShell from '../components/AuthShell'
import TextField from '../components/TextField'
import useSubmitLock from '../lib/useSubmitLock'
import useTitle from '../lib/useTitle'

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

// Only ever send people to a page inside this app, never to another site.
function safeTarget(from) {
  const path = from?.pathname
  if (typeof path !== 'string' || !path.startsWith('/') || path.startsWith('//')) return '/'
  return `${path}${from.search || ''}${from.hash || ''}`
}

export default function Login() {
  useTitle('Sign in')
  const { user, login, sessionEnded } = useAuth()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [busy, setBusy] = useState(false)
  const once = useSubmitLock()

  const target = safeTarget(location.state?.from)
  if (user) return <Navigate to={target} replace />

  async function onSubmit(event) {
    event.preventDefault()
    const next = {}
    if (!EMAIL.test(email.trim())) next.email = 'Enter your email address, like name@example.com.'
    if (!password) next.password = 'Enter your password.'
    setErrors(next)
    setFormError('')
    if (Object.keys(next).length) return
    await once(async () => {
      setBusy(true)
      try {
        await login(email.trim(), password)
      } catch (err) {
        setFormError(err.message)
        setBusy(false)
      }
    })
  }

  return (
    <AuthShell
      title="Find out why your sales moved."
      lead="Upload a sales file. Get a plain explanation of what changed and what to check next."
      footer={
        <>
          New here? <Link to="/register">Create an account</Link>
        </>
      }
    >
      {sessionEnded && (
        <p className="notice" role="status">
          Your session ended. Sign in again to carry on.
        </p>
      )}
      <form onSubmit={onSubmit} noValidate aria-busy={busy}>
        <TextField
          id="email"
          label="Email"
          type="email"
          maxLength={254}
          spellCheck={false}
          autoCapitalize="none"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={errors.email}
        />
        <TextField
          id="password"
          label="Password"
          type="password"
          maxLength={200}
          reveal
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={errors.password}
        />
        {formError && (
          <p className="form-error" role="alert">
            {formError}
          </p>
        )}
        <button type="submit" className="button" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </AuthShell>
  )
}
