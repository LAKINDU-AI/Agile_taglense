async function request(path, options = {}) {
  const res = await fetch(path, { credentials: 'same-origin', ...options })
  const body = await res.json().catch(() => ({}))
  if (!res.ok && !(body.uploaded && body.uploaded.length)) {
    const err = new Error(body.error || `Request failed (${res.status})`)
    err.status = res.status
    err.body = body
    throw err
  }
  return body
}

const json = (method, data) => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
})

export const api = {
  me: () => request('/api/me'),
  register: (email, password) => request('/api/register', json('POST', { email, password })),
  login: (email, password) => request('/api/login', json('POST', { email, password })),
  logout: () => request('/api/logout', { method: 'POST' }),
  images: () => request('/api/images'),
  upload: (files) => {
    const form = new FormData()
    for (const f of files) form.append('files', f)
    return request('/api/images', { method: 'POST', body: form })
  },
}
