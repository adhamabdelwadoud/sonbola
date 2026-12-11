const BASE = import.meta.env.VITE_API || ''
let token = localStorage.getItem('sanbula_token') || ''

export const setToken = (t) => { token = t || ''; t ? localStorage.setItem('sanbula_token', t) : localStorage.removeItem('sanbula_token') }
export const hasToken = () => !!token

async function req(path, opts = {}) {
  const r = await fetch(BASE + path, {
    ...opts,
    headers: { ...(opts.body && !(opts.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: opts.body && !(opts.body instanceof FormData) ? JSON.stringify(opts.body) : opts.body,
  })
  if (r.status === 401 && token) { setToken(''); location.reload() }
  if (!r.ok) {
    let msg = r.statusText
    try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail) } catch {}
    throw new Error(msg)
  }
  return r.json()
}

export const api = {
  login: (username, password) => req('/api/auth/login', { method: 'POST', body: { username, password } }),
  config: () => req('/api/config'),
  files: (dept) => req(`/api/departments/${dept}/files`),
  deleteFile: (dept, id) => req(`/api/departments/${dept}/files/${id}`, { method: 'DELETE' }),
  convs: (dept) => req(`/api/conversations?dept=${dept}`),
  createConv: (department) => req('/api/conversations', { method: 'POST', body: { department } }),
  messages: (id) => req(`/api/conversations/${id}/messages`),
  renameConv: (id, title) => req(`/api/conversations/${id}`, { method: 'PATCH', body: { title } }),
  deleteConv: (id) => req(`/api/conversations/${id}`, { method: 'DELETE' }),
  createUser: (u) => req('/api/users', { method: 'POST', body: u }),
  changePassword: (current, next) => req('/api/me/password', { method: 'PUT', body: { current, new: next } }),
  saveSettings: (s) => req('/api/settings', { method: 'PUT', body: s }),
  // first-run setup + AI key
  setupStatus: () => req('/api/setup'),
  setup: (body) => req('/api/setup', { method: 'POST', body }),
  testKey: (api_key, model) => req('/api/setup/test-key', { method: 'POST', body: { api_key, model: model || null } }),
  saveAi: (body) => req('/api/settings/ai', { method: 'PUT', body }),
  // admin: departments + users
  adminDepts: () => req('/api/admin/departments'),
  addDept: (d) => req('/api/admin/departments', { method: 'POST', body: d }),
  editDept: (id, d) => req(`/api/admin/departments/${id}`, { method: 'PUT', body: d }),
  orderDepts: (ids) => req('/api/admin/departments-order', { method: 'PUT', body: { ids } }),
  deleteDept: (id) => req(`/api/admin/departments/${id}`, { method: 'DELETE' }),
  users: () => req('/api/users'),
  deleteUser: (id) => req(`/api/users/${id}`, { method: 'DELETE' }),
  resetUserPw: (id, password) => req(`/api/users/${id}/password`, { method: 'PUT', body: { password } }),
}

/** Upload with real progress (XHR, since fetch has no upload progress). */
export function upload(dept, files, onProgress) {
  return new Promise((resolve, reject) => {
    const fd = new FormData()
    ;[...files].forEach((f) => fd.append('files', f))
    const x = new XMLHttpRequest()
    x.open('POST', `${BASE}/api/departments/${dept}/files`)
    x.setRequestHeader('Authorization', `Bearer ${token}`)
    x.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100))
    x.onload = () => {
      let j = {}
      try { j = JSON.parse(x.responseText) } catch {}
      x.status < 300 ? resolve(j) : reject(new Error(typeof j.detail === 'string' ? j.detail : x.statusText))
    }
    x.onerror = () => reject(new Error('Network error'))
    x.send(fd)
  })
}

/** POST + read a Server-Sent-Events stream. Yields parsed JSON events. */
export async function* stream(path, body, signal) {
  const r = await fetch(BASE + path, { method: 'POST', signal, headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify(body) })
  if (!r.ok) {
    let msg = r.statusText
    try { msg = (await r.json()).detail } catch {}
    throw new Error(msg)
  }
  const reader = r.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buf += dec.decode(value, { stream: true })
    let i
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const chunk = buf.slice(0, i)
      buf = buf.slice(i + 2)
      if (chunk.startsWith('data: ')) yield JSON.parse(chunk.slice(6))
    }
  }
}
