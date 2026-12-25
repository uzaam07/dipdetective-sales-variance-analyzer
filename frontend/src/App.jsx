import { Link, Route, Routes } from 'react-router-dom'
import ProtectedRoute from './components/ProtectedRoute'
import Admin from './pages/Admin'
import Compare from './pages/Compare'
import Dashboard from './pages/Dashboard'
import Help from './pages/Help'
import History from './pages/History'
import Login from './pages/Login'
import NewAnalysis from './pages/NewAnalysis'
import Privacy from './pages/Privacy'
import Register from './pages/Register'
import Result from './pages/Result'
import Settings from './pages/Settings'
import SignedOut from './pages/SignedOut'
import useTitle from './lib/useTitle'

function NotFound() {
  useTitle('Page not found')
  return (
    <main className="main solo" id="main">
      <div className="page narrow">
      <h1 className="page-title">This page does not exist</h1>
      <p className="lead">The link may be old, or the address may have a typing mistake. These pages do exist:</p>
      <ul className="rows">
        <li>
          <Link to="/">Start page</Link>
          <span className="muted">Try the sample, or see your latest analyses</span>
        </li>
        <li>
          <Link to="/new">New analysis</Link>
          <span className="muted">Upload a sales file</span>
        </li>
        <li>
          <Link to="/history">History</Link>
          <span className="muted">Your saved analyses</span>
        </li>
        <li>
          <Link to="/help">Help</Link>
          <span className="muted">How to prepare your file</span>
        </li>
      </ul>
      </div>
    </main>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/signed-out" element={<SignedOut />} />
      <Route path="/account-deleted" element={<SignedOut deleted />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/new" element={<NewAnalysis />} />
        <Route path="/history" element={<History />} />
        <Route path="/compare" element={<Compare />} />
        <Route path="/help" element={<Help />} />
        <Route path="/data" element={<Privacy />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/admin" element={<Admin />} />
        <Route path="/analyses/:id" element={<Result />} />
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}
