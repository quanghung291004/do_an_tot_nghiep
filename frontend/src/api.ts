import type {
  ActivitiesResponse,
  ChatMessage,
  Citation,
  DocumentSummary,
  Domain,
  Health,
  LoginResponse,
  SessionSummary,
  UserSummary,
} from './types'

const API = import.meta.env.VITE_API_BASE ?? ''
const TOKEN_STORAGE_KEY = 'vh_rag_auth_token'

export const getStoredToken = () => {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

export const setStoredToken = (token: string | null) => {
  try {
    if (token) window.localStorage.setItem(TOKEN_STORAGE_KEY, token)
    else window.localStorage.removeItem(TOKEN_STORAGE_KEY)
  } catch {
    // Ignore storage errors in restricted browsing modes
  }
}

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const token = getStoredToken()
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(extra ?? {}),
  }
}

async function parseError(response: Response, fallback: string): Promise<string> {
  try {
    const data = await response.json()
    if (data?.detail) return String(data.detail)
  } catch {
    const text = await response.text().catch(() => '')
    if (text) return text
  }
  return fallback
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, init)
  if (!response.ok) throw new Error(await parseError(response, `HTTP ${response.status}`))
  return response.json() as Promise<T>
}

export const getHealth = () => json<Health>('/api/health')
export const getDocuments = (domain?: Domain) =>
  json<DocumentSummary[]>(`/api/documents${domain ? `?domain=${domain}` : ''}`, {
    headers: authHeaders(),
  })
export const getTrashDocuments = (domain?: Domain) =>
  json<DocumentSummary[]>(`/api/documents/trash${domain ? `?domain=${domain}` : ''}`, {
    headers: authHeaders(),
  })
export const getLabels = () => json<string[]>('/api/labels')
export const getSessions = () => json<SessionSummary[]>('/api/sessions', { headers: authHeaders() })
export const getMessages = (id: string) =>
  json<ChatMessage[]>(`/api/sessions/${id}/messages`, { headers: authHeaders() })

export async function logoutApi() {
  await fetch(`${API}/api/auth/logout`, { method: 'POST' }).catch(() => undefined)
}

export async function login(username: string, password: string) {
  return json<LoginResponse>('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
}

export const getMe = () => json<UserSummary>('/api/auth/me', { headers: authHeaders() })

export const getStaff = () => json<UserSummary[]>('/api/admin/staff', { headers: authHeaders() })

export const createStaff = (payload: { username: string; display_name: string; password: string }) =>
  json<UserSummary>('/api/admin/staff', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(payload),
  })

export const updateStaffStatus = (id: string, is_active: boolean) =>
  json<UserSummary>(`/api/admin/staff/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ is_active }),
  })

export async function deleteStaff(id: string) {
  const response = await fetch(`${API}/api/admin/staff/${encodeURIComponent(id)}`, {
    method: 'DELETE',
    headers: authHeaders(),
  })
  if (!response.ok) throw new Error(await parseError(response, 'Không thể xóa tài khoản nhân viên'))
}

export const getActivities = (staffOnly = false) =>
  json<ActivitiesResponse>(`/api/admin/activities?staff_only=${staffOnly ? 'true' : 'false'}`, {
    headers: authHeaders(),
  })

export const markActivitiesRead = () =>
  json<{ unread_count: number }>('/api/admin/activities/read-all', {
    method: 'POST',
    headers: authHeaders(),
  })

export async function deleteSession(id: string) {
  const response = await fetch(`${API}/api/sessions/${id}`, {
    method: 'DELETE',
    headers: authHeaders(),
  })
  if (!response.ok) throw new Error('Không thể xóa phiên trò chuyện')
}

export const getMembers = () =>
  json<UserSummary[]>('/api/manage/members', { headers: authHeaders() })

export const createMember = (payload: {
  username: string
  display_name: string
  password: string
  labels: string[]
}) =>
  json<UserSummary>('/api/manage/members', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(payload),
  })

export const updateMemberLabels = (id: string, labels: string[]) =>
  json<UserSummary>(`/api/manage/members/${encodeURIComponent(id)}/labels`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ labels }),
  })

export const updateMemberStatus = (id: string, is_active: boolean) =>
  json<UserSummary>(`/api/manage/members/${encodeURIComponent(id)}/status`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ is_active }),
  })

export async function deleteMember(id: string) {
  const response = await fetch(`${API}/api/manage/members/${encodeURIComponent(id)}`, {
    method: 'DELETE',
    headers: authHeaders(),
  })
  if (!response.ok) throw new Error(await parseError(response, 'Không thể xóa tài khoản member'))
}

export async function restoreDocument(id: string) {
  return json<DocumentSummary>(`/api/documents/${encodeURIComponent(id)}/restore`, {
    method: 'POST',
    headers: authHeaders(),
  })
}

export async function permanentDeleteDocument(id: string) {
  const response = await fetch(`${API}/api/documents/${encodeURIComponent(id)}/permanent`, {
    method: 'DELETE',
    headers: authHeaders(),
  })
  if (!response.ok) throw new Error(await parseError(response, 'Không thể xóa vĩnh viễn tài liệu'))
}

export async function updateDocumentLabels(id: string, labels: string[]) {
  return json<DocumentSummary>(`/api/documents/${encodeURIComponent(id)}/labels`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ labels }),
  })
}

export async function deleteDocument(id: string) {
  const response = await fetch(`${API}/api/documents/${encodeURIComponent(id)}`, {
    method: 'DELETE',
    headers: authHeaders(),
  })
  if (!response.ok) throw new Error(await parseError(response, 'Không thể xóa tài liệu'))
}

export async function updateDocumentName(id: string, filename: string) {
  return json<DocumentSummary>(`/api/documents/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ filename }),
  })
}

export async function replaceDocumentFile(id: string, file: File) {
  const body = new FormData()
  body.append('file', file)
  return json<{ document_id: string; filename: string; status: string }>(
    `/api/documents/${encodeURIComponent(id)}/replace`,
    { method: 'PUT', body, headers: authHeaders() },
  )
}

export async function uploadDocument(file: File, domain: Domain, accessLabels: string[] = ['All']) {
  const body = new FormData()
  body.append('file', file)
  body.append('domain', domain)
  body.append('access_labels', JSON.stringify(accessLabels))
  return json<{ document_id: string; status: string }>('/api/documents/upload', {
    method: 'POST',
    body,
    headers: authHeaders(),
  })
}

export async function streamChat(
  query: string,
  domain: Domain,
  sessionId: string | null,
  onToken: (token: string) => void,
  onMeta: (id: string) => void,
  onDone: (citations: Citation[], refused: boolean, messageId: string) => void,
  signal?: AbortSignal,
) {
  const response = await fetch(`${API}/api/chat/stream`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ query, domain, session_id: sessionId }),
    signal,
  })
  if (!response.ok || !response.body) throw new Error('Không thể kết nối trợ lý')

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    buffer += decoder.decode(value, { stream: !done })
    const events = buffer.split('\n\n')
    buffer = events.pop() ?? ''
    for (const event of events) {
      const type = event.match(/^event: (.+)$/m)?.[1]
      const dataText = event.match(/^data: (.*)$/m)?.[1]
      if (!type || !dataText) continue
      const data = JSON.parse(dataText)
      if (type === 'meta') onMeta(String(data.session_id))
      if (type === 'token') onToken(String(data.delta))
      if (type === 'done') onDone(data.citations ?? [], Boolean(data.refused), String(data.message_id))
      if (type === 'error') throw new Error(String(data.message ?? 'RAG trả lỗi'))
    }
    if (done) break
  }
}

export const sourceUrl = (documentId: string, page?: number | null, search?: string | null) => {
  const fragments = [page ? `page=${page}` : '', search ? `search=${encodeURIComponent(search)}` : ''].filter(Boolean)
  return `${API}/api/documents/${encodeURIComponent(documentId)}/source${fragments.length ? `#${fragments.join('&')}` : ''}`
}

export const highlightUrl = (
  documentId: string,
  page?: number | null,
  query?: string | null,
  title?: string | null,
  nodeId?: string | null,
) => {
  const searchParams = new URLSearchParams()
  if (page) searchParams.set('page', String(page))
  if (query) searchParams.set('q', query)
  if (title) searchParams.set('title', title)
  if (nodeId) searchParams.set('node_id', nodeId)
  return `${API}/api/documents/${encodeURIComponent(documentId)}/highlight?${searchParams.toString()}`
}
