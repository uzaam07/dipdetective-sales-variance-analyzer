import { Link, Navigate } from 'react-router-dom'
import { useAuth } from '../AuthContext'
import AuthShell from '../components/AuthShell'
import useTitle from '../lib/useTitle'

// Shown after signing out, and after an account is deleted.
export default function SignedOut({ deleted = false }) {
  useTitle(deleted ? 'Account deleted' : 'Signed out')
  const { user } = useAuth()
  if (user) return <Navigate to="/" replace />
  if (deleted) {
    return (
      <AuthShell
        title="Your account is deleted"
        lead="Your analyses, settings and sign-in were removed. Sign-in records are kept for up to 180 days, without your email address."
      >
        <div className="signed-out-actions">
          <Link to="/register" className="button">
            Create a new account
          </Link>
          <Link to="/login">Sign in to another account</Link>
        </div>
      </AuthShell>
    )
  }
  return (
    <AuthShell title="You are signed out" lead="This device can no longer open your analyses. They are still saved on your account.">
      <div className="signed-out-actions">
        <Link to="/login" className="button">
          Sign in again
        </Link>
        <Link to="/register">Create another account</Link>
      </div>
      <p>On a shared computer, close the browser window as well.</p>
    </AuthShell>
  )
}
