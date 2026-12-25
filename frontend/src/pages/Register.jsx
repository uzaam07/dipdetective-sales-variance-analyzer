import { useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { useAuth } from '../AuthContext'
import AuthShell from '../components/AuthShell'
import TextField from '../components/TextField'
import useSubmitLock from '../lib/useSubmitLock'
import useTitle from '../lib/useTitle'

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

export default function Register() {
  useTitle('Create an account')
  const { user, register } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [busy, setBusy] = useState(false)
  const once = useSubmitLock()

  if (user) return <Navigate to="/" replace />

  async function onSubmit(event) {
    event.preventDefault()
    const next = {}
    if (!EMAIL.test(email.trim())) next.email = 'Enter a valid email address, like name@example.com.'
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      next.password = 'Use at least 8 characters, with at least one letter and one number.'
    }
    if (confirm !== password) next.confirm = 'The two passwords are not the same.'
    setErrors(next)
    setFormError('')
    if (Object.keys(next).length) return
    await once(async () => {
      setBusy(true)
      try {
        await register(email.trim(), password)
      } catch (err) {
        setFormError(err.message)
        setBusy(false)
      }
    })
  }

  return (
    <AuthShell
      title="Create your account"
      lead="It takes a minute. Then upload a sales file, or try the sample data first."
      footer={
        <>
          Already have an account? <Link to="/login">Sign in</Link>
        </>
      }
    >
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
          maxLength={72}
          reveal
          autoComplete="new-password"
          hint="At least 8 characters, with a letter and a number."
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={errors.password}
        />
        <TextField
          id="confirm"
          label="Type the password again"
          type="password"
          maxLength={72}
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          error={errors.confirm}
        />
        {formError && (
          <p className="form-error" role="alert">
            {formError}
          </p>
        )}
        <button type="submit" className="button" disabled={busy}>
          {busy ? 'Creating account…' : 'Create account'}
        </button>
      </form>
    </AuthShell>
  )
}
