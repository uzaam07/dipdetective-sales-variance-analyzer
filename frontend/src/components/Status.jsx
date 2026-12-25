export function Loading({ children = 'Loading…' }) {
  return (
    <p className="status" role="status">
      {children}
    </p>
  )
}

// Grey placeholder shapes in the layout of what is coming, instead of a turning wheel.
export function Skeleton({ variant = 'list', label = 'Loading' }) {
  return (
    <div className={`skeleton skeleton-${variant}`} role="status">
      <span className="visually-hidden">{label}…</span>
      {Array.from({ length: variant === 'result' ? 9 : 3 }, (_, i) => (
        <span key={i} className="skeleton-line" aria-hidden="true" />
      ))}
    </div>
  )
}

export function ErrorBox({ message, onRetry }) {
  return (
    <div className="error-box" role="alert">
      <p>{message}</p>
      {onRetry && (
        <button type="button" className="link-button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  )
}

export function Empty({ title, children }) {
  return (
    <div className="empty">
      <p className="empty-title">{title}</p>
      {children}
    </div>
  )
}
