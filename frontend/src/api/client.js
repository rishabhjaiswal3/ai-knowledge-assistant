const API_URL = import.meta.env.VITE_API_URL
if (!API_URL) throw new Error('VITE_API_URL is not set. Add it to frontend/.env and restart npm run dev.')

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

// FastAPI sends either {"detail": "text"} or {"detail": [{loc, msg}, ...]} for validation errors.
function errorMessage(data, status) {
  const detail = data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const field = d.loc?.at(-1)
        const msg = String(d.msg).replace(/^Value error, /, '')
        return field && field !== 'body' ? `${field}: ${msg}` : msg
      })
      .join('. ')
  }
  return `Request failed (${status})`
}

export async function apiFetch(path, { method = 'GET', body } = {}) {
  // FormData (file uploads) sets its own multipart Content-Type with a boundary.
  const isFormData = body instanceof FormData
  const headers = {}
  if (body !== undefined && !isFormData) headers['Content-Type'] = 'application/json'

  let res
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body === undefined || isFormData ? body : JSON.stringify(body),
      credentials: 'include', // send/receive the HTTP-only session cookie
    })
  } catch {
    throw new ApiError('Cannot reach the server. Is the backend running?', 0)
  }

  const text = await res.text()
  let data = null
  if (text) {
    try { data = JSON.parse(text) } catch { data = null }
  }

  if (!res.ok) throw new ApiError(errorMessage(data, res.status), res.status)
  return data
}