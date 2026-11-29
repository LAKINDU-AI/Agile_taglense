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
  requestReset: (email) => request('/api/password-reset/request', json('POST', { email })),
  confirmReset: (token, password) => request('/api/password-reset/confirm', json('POST', { token, password })),
  // tags: only images that have ALL of these tags (an empty list means every image)
  images: (tags = []) => request(`/api/images${tags.length ? `?tags=${encodeURIComponent(tags.join(','))}` : ''}`),
  upload: (files) => {
    const form = new FormData()
    for (const f of files) form.append('files', f)
    return request('/api/images', { method: 'POST', body: form })
  },
  retag: (imageId) => request(`/api/images/${imageId}/retag`, { method: 'POST' }),
  deleteImage: (imageId) => request(`/api/images/${imageId}`, { method: 'DELETE' }),
  myTags: () => request('/api/tags'),
  addTag: (imageId, name) => request(`/api/images/${imageId}/tags`, json('POST', { name })),
  renameTag: (imageId, tagId, name) => request(`/api/images/${imageId}/tags/${tagId}`, json('PATCH', { name })),
  removeTag: (imageId, tagId) => request(`/api/images/${imageId}/tags/${tagId}`, { method: 'DELETE' }),
}
