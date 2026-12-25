import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useAuth } from '../AuthContext'
import DataTable from '../components/DataTable'
import { ErrorBox, Skeleton } from '../components/Status'
import { longDate } from '../lib/format'
import useResource from '../lib/useResource'
import useSubmitLock from '../lib/useSubmitLock'
import useTitle from '../lib/useTitle'

const LABELS = [
  ['users', 'Accounts'],
  ['active_users', 'Active'],
  ['admins', 'Admins'],
  ['signups_last_7_days', 'New in 7 days'],
  ['analyses', 'Analyses saved'],
  ['waiting_uploads', 'Files waiting'],
]

export default function Admin() {
  useTitle('Admin')
  const { user } = useAuth()
  const once = useSubmitLock()
  const overview = useResource('admin:overview', () => api.admin.overview())
  const users = useResource('admin:users', () => api.admin.users())
  const audit = useResource('admin:audit', () => api.admin.audit())
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState('')

  // The server checks the role on every request. This only keeps the page from showing to people who cannot use it.
  if (!user.is_admin) {
    return (
      <div className="narrow">
        <h1 className="page-title">This page is for admins</h1>
        <p>
          <Link to="/">Go to the start page</Link>
        </p>
      </div>
    )
  }

  function toggle(row) {
    once(async () => {
      setBusy(row.id)
      setError('')
      try {
        await api.admin.setActive(row.id, !row.is_active)
        users.reload()
        overview.reload()
        audit.reload()
      } catch (err) {
        setError(err.message)
      }
      setBusy(null)
    })
  }

  const userColumns = [
    { key: 'email', label: 'Email' },
    { key: 'created_at', label: 'Joined', render: (r) => longDate(r.created_at) },
    { key: 'analyses', label: 'Analyses', numeric: true },
    { key: 'role', label: 'Role', render: (r) => (r.is_admin ? <span className="tag">Admin</span> : 'Member') },
    { key: 'status', label: 'Status', render: (r) => (r.is_active ? 'Active' : 'Deactivated') },
    {
      key: 'action',
      label: 'Action',
      render: (r) =>
        r.is_admin || r.id === user.id ? (
          <span className="muted">Set from the command line</span>
        ) : (
          <button type="button" className="link-button" disabled={busy === r.id} onClick={() => toggle(r)}>
            {r.is_active ? 'Deactivate' : 'Reactivate'}
            <span className="visually-hidden"> {r.email}</span>
          </button>
        ),
    },
  ]
  const auditColumns = [
    { key: 'at', label: 'When', render: (r) => new Date(r.at).toLocaleString('en-IN') },
    { key: 'action', label: 'What happened' },
    { key: 'target', label: 'Account' },
    { key: 'ip', label: 'Address' },
  ]

  return (
    <div>
      <h1 className="page-title">Admin</h1>
      <p className="lead">Accounts and recent activity. Passwords and files are never shown here.</p>
      {error && <ErrorBox message={error} />}

      <section aria-labelledby="overview-title">
        <h2 id="overview-title" className="visually-hidden">
          Overview
        </h2>
        {overview.loading && <Skeleton label="Loading the overview" />}
        {overview.error && !overview.data && <ErrorBox message={overview.error} onRetry={overview.reload} />}
        {overview.data && (
          <dl className="stat-grid">
            {LABELS.map(([key, label]) => (
              <div key={key}>
                <dt>{label}</dt>
                <dd>{overview.data[key]}</dd>
              </div>
            ))}
          </dl>
        )}
      </section>

      <section className="block" aria-labelledby="users-title">
        <h2 id="users-title" className="section-title">
          Accounts
        </h2>
        {users.loading && <Skeleton label="Loading accounts" />}
        {users.error && !users.data && <ErrorBox message={users.error} onRetry={users.reload} />}
        {users.data && <DataTable caption="Accounts" columns={userColumns} rows={users.data.items} />}
      </section>

      <section className="block" aria-labelledby="audit-title">
        <h2 id="audit-title" className="section-title">
          Recent activity
        </h2>
        {audit.loading && <Skeleton label="Loading activity" />}
        {audit.error && !audit.data && <ErrorBox message={audit.error} onRetry={audit.reload} />}
        {audit.data && <DataTable caption="Recent activity" columns={auditColumns} rows={audit.data.items} />}
      </section>
    </div>
  )
}
