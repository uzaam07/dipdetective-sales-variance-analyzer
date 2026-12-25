// The only place that talks to the backend.
export const TOKEN_KEY = 'dipdetective.token'
const BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(token) {
  try {
    localStorage.setItem(TOKEN_KEY, token)
  } catch {
    // Storage blocked: the session lasts until the page closes.
  }
}

// Only the sign-in token is removed here. Saved preferences live under another key and stay.
export function clearToken() {
  try {
    localStorage.removeItem(TOKEN_KEY)
  } catch {
    // Nothing to clear.
  }
}

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

// Used when the server sends no usable message (a proxy page, a timeout, an outage).
function fallbackMessage(status) {
  if (status >= 500) return 'Something went wrong on our side. Please try again in a moment.'
  const known = {
    400: 'That request could not be processed. Check what you entered and try again.',
    401: 'Please sign in again.',
    403: 'You do not have access to that.',
    404: 'That could not be found.',
    413: 'That file or request is too large.',
    429: 'Too many attempts. Wait a few minutes and try again.',
  }
  return known[status] || 'Something went wrong. Please try again.'
}

let onUnauthorized = null
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn
}

// ---- cache: in memory only, so private data is gone when the tab closes or the user signs out.
const cache = new Map()
export const peek = (key) => cache.get(key)
export const clearCache = () => cache.clear()

async function send(path, { method = 'GET', json, form, auth = true, quiet = false } = {}) {
  const headers = {}
  const token = getToken()
  if (auth && token) headers.Authorization = `Bearer ${token}`
  let body
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  } else if (form) {
    body = form
  }

  let res
  try {
    res = await fetch(`${BASE}${path}`, { method, headers, body })
  } catch {
    throw new ApiError('Cannot reach the server. Check your connection and that the backend is running, then try again.', 0, 'network')
  }

  if (!res.ok) {
    let data = null
    try {
      data = await res.json()
    } catch {
      data = null
    }
    const text = typeof data?.error?.message === 'string' ? data.error.message : fallbackMessage(res.status)
    const error = new ApiError(text, res.status, data?.error?.code || 'unknown')
    if (res.status === 401 && auth && !quiet && onUnauthorized) onUnauthorized()
    throw error
  }
  return res
}

async function getJson(path, options) {
  const res = await send(path, options)
  return res.json()
}

async function cachedGet(key, path) {
  const data = await getJson(path)
  cache.set(key, data)
  return data
}

function remember(analysis) {
  cache.set(`analysis:${analysis.id}`, analysis)
  cache.delete('list') // the list is out of date now; it reloads next time it is shown
  return analysis
}

// Hands a response to the browser as a file download.
async function saveFile(res, name) {
  const url = URL.createObjectURL(await res.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export const api = {
  register: (email, password) =>
    getJson('/api/auth/register', { method: 'POST', json: { email, password }, auth: false }),
  login: (email, password) =>
    getJson('/api/auth/login', { method: 'POST', json: { email, password }, auth: false }),
  me: () => getJson('/api/auth/me'),
  async logout() {
    try {
      await send('/api/auth/logout', { method: 'POST', quiet: true })
    } catch {
      // Even if the server cannot be reached, the token is removed on this device.
    }
  },
  upload: (file) => {
    const form = new FormData()
    form.append('file', file)
    return getJson('/api/uploads', { method: 'POST', form })
  },
  createAnalysis: async (payload) => remember(await getJson('/api/analyses', { method: 'POST', json: payload })),
  sample: async (payload = {}) => remember(await getJson('/api/sample', { method: 'POST', json: payload })),
  listAnalyses: () => cachedGet('list', '/api/analyses'),
  getAnalysis: (id) => cachedGet(`analysis:${id}`, `/api/analyses/${encodeURIComponent(id)}`),
  async deleteAnalysis(id) {
    const result = await getJson(`/api/analyses/${encodeURIComponent(id)}`, { method: 'DELETE' })
    cache.delete(`analysis:${id}`)
    const list = cache.get('list')
    if (list) cache.set('list', { items: list.items.filter((item) => item.id !== id) })
    return result
  },
  changePassword: (current, next) =>
    getJson('/api/auth/password', { method: 'POST', json: { current_password: current, new_password: next } }),
  signOutEverywhere: () => getJson('/api/auth/logout-all', { method: 'POST' }),
  admin: {
    overview: () => getJson('/api/admin/overview'),
    users: () => getJson('/api/admin/users'),
    audit: () => getJson('/api/admin/audit?limit=50'),
    setActive: (id, active) =>
      getJson(`/api/admin/users/${encodeURIComponent(id)}/${active ? 'activate' : 'deactivate'}`, { method: 'POST' }),
  },
  getPreferences: () => getJson('/api/preferences'),
  savePreferences: (patch) => getJson('/api/preferences', { method: 'PUT', json: patch }),
  async download(id, format) {
    await saveFile(await send(`/api/analyses/${encodeURIComponent(id)}/export?format=${format}`), `dipdetective-analysis-${id}.${format}`)
  },
  // Everything kept about the signed-in person, as one JSON file.
  async exportData() {
    await saveFile(await send('/api/auth/export'), 'dipdetective-my-data.json')
  },
  deleteAccount: (password) => getJson('/api/auth/delete-account', { method: 'POST', json: { password } }),
}
