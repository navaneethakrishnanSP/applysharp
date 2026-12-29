// Same origin by default (the Docker image). In development the API runs on port 8000.
const DEFAULT_API = process.env.NODE_ENV === 'development' ? 'http://localhost:8000' : ''
const API = (process.env.NEXT_PUBLIC_API_URL || DEFAULT_API).replace(/\/+$/, '')

export function errorMessage(data, status) {
  if (typeof data?.detail === 'string') return data.detail
  // FastAPI reports invalid fields as a list
  if (Array.isArray(data?.detail)) {
    return data.detail.map(d => `${String(d.loc?.at(-1) ?? 'field').replace(/_/g, ' ')}: ${d.msg}`).join('. ')
  }
  return `Server error (${status}).`
}

async function request(path, { password, ...opts } = {}) {
  const headers = { ...opts.headers, ...(password ? { 'X-App-Password': encodePassword(password) } : {}) }
  let res
  try {
    res = await fetch(API + path, { ...opts, headers })
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running.')
  }
  if (!res.ok) throw new Error(errorMessage(await res.json().catch(() => null), res.status))
  return res
}

// Headers only carry Latin-1, so passwords are percent-encoded and decoded by the server.
export const encodePassword = p => encodeURIComponent(p)

const json = (password, body) => ({
  method: 'POST', password, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export const getConfig = async () => (await request('/api/config')).json()
export const login = password => request('/api/login', { method: 'POST', password })
export const analyze = async (password, form) =>
  (await request('/api/analyze', { method: 'POST', password, body: form })).json()
export const generate = async (password, body) => (await request('/api/generate', json(password, body))).json()
export const makeDocx = async (password, text, kind) =>
  (await request('/api/docx', json(password, { text, kind }))).blob()
