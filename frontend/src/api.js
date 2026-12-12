const KEY = 'dm_token'
let onUnauthorized = () => {}
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn }
export const getToken = () => { try { return localStorage.getItem(KEY) } catch { return null } }
export const setToken = (t) => { try { t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY) } catch { /* storage blocked */ } }

async function call(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...(getToken() ? { Authorization: `Bearer ${getToken()}` } : {}) }
  let res
  try { res = await fetch(path, { ...opts, headers }) } catch { throw new Error('Backend not reachable. Start it: uvicorn server.api:app --port 8000') }
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith('/api/auth/login')) onUnauthorized()
    const d = body.detail
    throw new Error(Array.isArray(d) ? d.map((x) => x.msg).join('; ') : d || `Request failed (${res.status})`)
  }
  return body
}
export const health = () => call('/api/health')
export const signup = (data) => call('/api/auth/signup', { method: 'POST', body: JSON.stringify(data) })
export const login = (data) => call('/api/auth/login', { method: 'POST', body: JSON.stringify(data) })
export const me = () => call('/api/auth/me')
export const logout = () => call('/api/auth/logout', { method: 'POST' })
export const listIncidents = () => call('/api/incidents')
export const createIncident = (data) => call('/api/incidents', { method: 'POST', body: JSON.stringify(data) })
export const decide = (id, verb) => call(`/api/actions/${id}/${verb}`, { method: 'POST' })
