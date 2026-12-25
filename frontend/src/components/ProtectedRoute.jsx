import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../AuthContext'
import Layout from './Layout'

export default function ProtectedRoute() {
  const { user, ready } = useAuth()
  const location = useLocation()
  if (!ready) {
    return (
      <p className="boot" role="status">
        Loading…
      </p>
    )
  }
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />
  return <Layout />
}
