const BASE = 'http://localhost:8000'

async function request(getToken, path, body) {
  const token = await getToken()
  let res
  try {
    res = await fetch(BASE + path, {
      method: body ? 'POST' : 'GET',
      headers: { Authorization: `Bearer ${token}`, ...(body && { 'Content-Type': 'application/json' }) },
      body: body && JSON.stringify(body),
    })
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running and check its terminal for errors.')
  }
  const data = await res.json().catch(() => ({}))
  if (res.ok) return data
  const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join('. ') : data.detail
  const message = {
    401: 'Your session was not accepted. Sign out and sign in again.',
    404: 'That case was not found. Open a new one.',
  }[res.status] || detail || `Request failed (${res.status}).`
  throw Object.assign(new Error(message), { status: res.status })
}

export const createGame = (t, tier) => request(t, '/games/', { tier })
export const getGame = (t, id) => request(t, `/games/${id}`)
export const queryGame = (t, id, sequence) => request(t, `/games/${id}/query`, { sequence })
export const submitCode = (t, id, code) => request(t, `/games/${id}/submit`, { code })