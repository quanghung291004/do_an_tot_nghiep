export type Domain = 'phap_luat' | 'giao_duc'

export interface Citation {
  document_id: string | null
  filename: string | null
  node_id: string | null
  title: string | null
  page_start: number | null
  page_end: number | null
  snippet?: string | null
}

export interface ChatMessage {
  id: string
  session_id: string
  role: 'user' | 'assistant'
  content: string
  citations: Citation[]
  refused: boolean
  created_at: string
}

export interface SessionSummary {
  id: string
  domain: Domain
  title: string
  created_at: string
  updated_at: string
}

export interface DocumentSummary {
  id: string
  filename: string
  domain: Domain
  total_pages: number
  created_at: string
  status: 'processing' | 'ready' | 'error'
  access_labels: string[]
  is_deleted?: boolean
  deleted_at?: string | null
  deleted_by?: string | null
}

export interface Health {
  status: 'ok' | 'degraded'
  qdrant: boolean
  database: boolean
}

export type UserRole = 'admin' | 'staff' | 'member'

export interface UserSummary {
  id: string
  username: string
  display_name: string
  role: UserRole
  is_active: boolean
  labels: string[]
  created_at: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: UserSummary
}

export interface ActivityLog {
  id: string
  actor_id: string | null
  actor_username: string
  actor_role: string
  action: string
  target_type: string
  target_id: string | null
  target_name: string
  domain: string | null
  details: string | null
  is_read: boolean
  created_at: string
}

export interface ActivitiesResponse {
  items: ActivityLog[]
  unread_count: number
}
