import { useEffect, useRef, useState, type FormEvent } from 'react'
import {
  AlertCircle,
  BookOpen,
  Check,
  ChevronRight,
  FileText,
  GraduationCap,
  LoaderCircle,
  Menu,
  MessageSquare,
  MoreHorizontal,
  PanelRightClose,
  Plus,
  Scale,
  Send,
  ShieldCheck,
  Square,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import {
  deleteDocument,
  deleteSession,
  getDocuments,
  getHealth,
  getMe,
  getMessages,
  getSessions,
  getStoredToken,
  highlightUrl,
  logoutApi,
  setStoredToken,
  sourceUrl,
  streamChat,
  uploadDocument,
} from './api'
import { ManagementView } from './components/ManagementView'
import type { ChatMessage, Citation, DocumentSummary, Domain, SessionSummary, UserSummary } from './types'

const domainMeta = {
  phap_luat: { label: 'Pháp luật', short: 'Luật', Icon: Scale },
  giao_duc: { label: 'Giáo dục', short: 'Giáo dục', Icon: GraduationCap },
} as const

const suggestions: Record<Domain, string[]> = {
  phap_luat: [
    'Thời giờ làm việc bình thường được quy định thế nào?',
    'Người lao động có quyền nghỉ phép năm bao nhiêu ngày?',
  ],
  giao_duc: [
    'Khi nào sinh viên bị cảnh báo học tập?',
    'Điều kiện xét tốt nghiệp được quy định ra sao?',
  ],
}

function App() {
  const [domain, setDomain] = useState<Domain>('phap_luat')
  const [documents, setDocuments] = useState<DocumentSummary[]>([])
  const [sessions, setSessions] = useState<SessionSummary[]>([])
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [activeDocument, setActiveDocument] = useState<{ id: string; name: string; page: number | null } | null>(null)
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null)
  const [sourceMode, setSourceMode] = useState<'highlight' | 'pdf'>('highlight')
  const [highlightZoom, setHighlightZoom] = useState<number>(100)
  const [health, setHealth] = useState<'online' | 'offline' | 'checking'>('checking')
  const [notice, setNotice] = useState<string | null>(null)
  const [view, setView] = useState<'chat' | 'manage'>('chat')
  const [user, setUser] = useState<UserSummary | null>(null)
  const [unreadActivities, setUnreadActivities] = useState(0)
  const endRef = useRef<HTMLDivElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const activeRequestRef = useRef(0)

  const cancelActiveStream = () => {
    activeRequestRef.current += 1
    if (abortRef.current) {
      abortRef.current.abort()
      abortRef.current = null
    }
    setLoading(false)
  }

  const refreshData = async () => {
    const [nextDocuments, nextSessions] = await Promise.all([getDocuments(), getSessions()])
    setDocuments(nextDocuments)
    setSessions(nextSessions)
  }

  useEffect(() => {
    void refreshData().catch(() => setHealth('offline'))
    void getHealth().then(() => setHealth('online')).catch(() => setHealth('offline'))
    if (getStoredToken()) {
      void getMe()
        .then((profile) => setUser(profile))
        .catch(() => {
          setStoredToken(null)
          setUser(null)
        })
    }
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages])

  useEffect(() => {
    if (!documents.some((item) => item.status === 'processing')) return
    const timer = window.setInterval(() => void refreshData().catch(() => undefined), 3000)
    return () => window.clearInterval(timer)
  }, [documents])

  const startNewChat = () => {
    cancelActiveStream()
    setSessionId(null)
    setMessages([])
    setQuery('')
    setSidebarOpen(false)
    setActiveDocument(null)
  }

  const openSession = async (session: SessionSummary) => {
    cancelActiveStream()
    const requestToken = activeRequestRef.current
    try {
      setLoading(true)
      const loadedMessages = await getMessages(session.id)
      if (activeRequestRef.current !== requestToken) return
      setMessages(loadedMessages)
      setSessionId(session.id)
      setDomain(session.domain)
      setSidebarOpen(false)
    } catch (error) {
      if (activeRequestRef.current !== requestToken) return
      setNotice(error instanceof Error ? error.message : 'Không thể tải hội thoại')
    } finally {
      if (activeRequestRef.current === requestToken) setLoading(false)
    }
  }

  const renderCitedText = (content: string, citations: Citation[]) => {
    if (!citations.length) return content
    const parts = content.split(/(\[\d+\])/g)
    return parts.map((part, idx) => {
      const match = part.match(/^\[(\d+)\]$/)
      if (!match) return <span key={idx}>{part}</span>
      const citationIndex = Number(match[1]) - 1
      const citation = citations[citationIndex]
      if (!citation) return <span key={idx}>{part}</span>
      return (
        <button
          key={idx}
          type="button"
          className="inline-cite"
          onClick={() => openCitation(citation)}
          title={`${citation.filename ?? 'Tài liệu'} · ${citation.title ?? ''} (tr.${citation.page_start ?? '—'})`.trim()}
        >
          {part}
        </button>
      )
    })
  }

  const openCitation = (citation: Citation) => {
    if (!citation.document_id) return
    setActiveCitation(citation)
    setActiveDocument({
      id: citation.document_id,
      name: citation.filename ?? 'Tài liệu nguồn',
      page: citation.page_start,
    })
    setSourceMode('highlight')
  }

  const submit = async (event?: FormEvent, value?: string) => {
    event?.preventDefault()
    const text = (value ?? query).trim()
    if (!text || loading) return
    const now = new Date().toISOString()
    const temporaryId = `assistant-${Date.now()}`
    const controller = new AbortController()
    abortRef.current = controller
    const requestId = ++activeRequestRef.current
    const isStale = () => activeRequestRef.current !== requestId

    setQuery('')
    setLoading(true)
    setMessages((current) => [
      ...current,
      { id: `user-${Date.now()}`, session_id: sessionId ?? '', role: 'user', content: text, citations: [], refused: false, created_at: now },
      { id: temporaryId, session_id: sessionId ?? '', role: 'assistant', content: '', citations: [], refused: false, created_at: now },
    ])

    try {
      await streamChat(
        text,
        domain,
        sessionId,
        (token) => {
          if (isStale()) return
          setMessages((current) => current.map((message) => message.id === temporaryId ? { ...message, content: message.content + token } : message))
        },
        (id) => {
          if (isStale()) return
          setSessionId(id)
        },
        (citations, refused, messageId) => {
          if (isStale()) return
          setMessages((current) => current.map((message) => message.id === temporaryId ? { ...message, id: messageId, citations, refused } : message))
          if (!refused && citations.length > 0 && window.innerWidth >= 960) {
            openCitation(citations[0])
          }
          void refreshData().catch(() => undefined)
        },
        controller.signal,
      )
    } catch (error) {
      if (isStale() || (error instanceof DOMException && error.name === 'AbortError')) return
      const message = error instanceof Error ? error.message : 'Không thể nhận câu trả lời'
      setMessages((current) => current.map((item) => item.id === temporaryId ? { ...item, content: `Hệ thống chưa thể trả lời: ${message}`, refused: true } : item))
    } finally {
      if (!isStale()) {
        abortRef.current = null
        setLoading(false)
      }
    }
  }

  const removeSession = async (id: string) => {
    if (!window.confirm('Xóa cuộc trò chuyện này?')) return
    await deleteSession(id)
    if (sessionId === id) startNewChat()
    await refreshData()
  }

  const removeDocument = async (document: DocumentSummary) => {
    if (!window.confirm(`Xóa “${document.filename}” khỏi kho tài liệu?`)) return
    await deleteDocument(document.id)
    if (activeDocument?.id === document.id) setActiveDocument(null)
    await refreshData()
  }

  const filteredDocuments = documents.filter((item) => item.domain === domain)
  const DomainIcon = domainMeta[domain].Icon
  const canManage = user?.role === 'admin' || user?.role === 'staff'

  const handleLogout = () => {
    void logoutApi()
    setStoredToken(null)
    setUser(null)
    setUnreadActivities(0)
    setView('chat')
    setNotice('Đã đăng xuất.')
    void refreshData().catch(() => undefined)
  }

  if (view === 'manage') {
    return (
      <>
        <ManagementView
          user={user}
          documents={documents}
          onAuthenticated={(loggedInUser) => {
            setUser(loggedInUser)
            void refreshData().catch(() => undefined)
            if (loggedInUser.role === 'member') {
              setView('chat')
              setNotice(`Xin chào ${loggedInUser.display_name} (Member · Nhãn: ${loggedInUser.labels.join(', ') || 'chưa gán'})`)
            } else {
              setNotice(`Xin chào ${loggedInUser.display_name} (${loggedInUser.role === 'admin' ? 'Admin' : 'Staff'})`)
            }
          }}
          onLogout={handleLogout}
          onBackToChat={() => setView('chat')}
          onRefreshDocuments={refreshData}
          onUnreadChange={setUnreadActivities}
          onNotice={setNotice}
        />
        {notice && <div className="toast"><Check size={16} /><span>{notice}</span><button onClick={() => setNotice(null)} aria-label="Đóng thông báo"><X size={15} /></button></div>}
      </>
    )
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? 'is-open' : ''}`}>
        <div className="brand-row">
          <div className="brand-mark"><BookOpen size={21} strokeWidth={1.8} /></div>
          <div>
            <strong>AI Document</strong>
            <span>Chatbot RAG</span>
          </div>
          <button className="icon-button sidebar-close" onClick={() => setSidebarOpen(false)} aria-label="Đóng menu"><X size={18} /></button>
        </div>

        <button className="new-chat" onClick={startNewChat}><Plus size={17} /> Cuộc trò chuyện mới</button>

        <nav className="sidebar-section" aria-label="Lịch sử chat">
          <div className="section-label"><span>Lịch sử gần đây</span><MessageSquare size={14} /></div>
          <div className="session-list">
            {sessions.length === 0 && <p className="muted-empty">Chưa có cuộc trò chuyện nào.</p>}
            {sessions.map((session) => (
              <div className={`session-row ${session.id === sessionId ? 'active' : ''}`} key={session.id}>
                <button className="session-main" onClick={() => void openSession(session)}>
                  <span>{session.title}</span>
                  <small>{new Date(session.updated_at).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })}</small>
                </button>
                <button className="row-action" onClick={() => void removeSession(session.id)} aria-label="Xóa hội thoại"><Trash2 size={14} /></button>
              </div>
            ))}
          </div>
        </nav>

        <div className="sidebar-documents">
          <div className="section-label"><span>Tài liệu · {filteredDocuments.length}</span>{canManage && <button onClick={() => setUploadOpen(true)} aria-label="Tải tài liệu"><Upload size={14} /></button>}</div>
          <div className="document-list">
            {filteredDocuments.map((document) => (
              <div className="sidebar-document" key={document.id}>
                <FileText size={17} />
                <button onClick={() => { setActiveCitation(null); setSourceMode('pdf'); setActiveDocument({ id: document.id, name: document.filename, page: 1 }) }} title={document.filename}>
                  <span>{document.filename}</span>
                  <small>{document.status === 'ready' ? `${document.total_pages} trang` : document.status === 'processing' ? 'Đang lập chỉ mục' : 'Lập chỉ mục lỗi'}</small>
                </button>
                {canManage && <button className="row-action" onClick={() => void removeDocument(document)} aria-label="Xóa tài liệu"><Trash2 size={13} /></button>}
              </div>
            ))}
            {filteredDocuments.length === 0 && <p className="muted-empty">Chưa có tài liệu được cấp quyền trong miền này.</p>}
          </div>
        </div>

        <div className="sidebar-footer">
          <span className={`status-dot ${health}`} />
          <span>{health === 'online' ? 'Hệ thống sẵn sàng' : health === 'checking' ? 'Đang kiểm tra' : 'Backend chưa kết nối'}</span>
          <MoreHorizontal size={16} />
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div className="topbar-title">
            <button className="icon-button mobile-menu" onClick={() => setSidebarOpen(true)} aria-label="Mở menu"><Menu size={19} /></button>
            <div>
              <span>Không gian tri thức</span>
              <h1>Hỏi đáp tài liệu</h1>
            </div>
          </div>
          <div className="topbar-actions">
            <div className="domain-switch" role="group" aria-label="Chọn miền tri thức">
              {(Object.keys(domainMeta) as Domain[]).map((key) => {
                const MetaIcon = domainMeta[key].Icon
                return <button key={key} className={key === domain ? 'active' : ''} onClick={() => { setDomain(key); startNewChat() }}><MetaIcon size={16} />{domainMeta[key].short}</button>
              })}
            </div>
            {user?.role === 'member' ? (
              <button className="upload-button" onClick={handleLogout} title={`Nhãn của bạn: ${user.labels.join(', ') || 'chưa gán'}`}>
                <ShieldCheck size={17} />
                {user.display_name} · Đăng xuất
              </button>
            ) : (
              <button className="upload-button" onClick={() => setView('manage')}>
                <ShieldCheck size={17} />
                {user ? `Quản lý (${user.role === 'admin' ? 'Admin' : 'Staff'})` : 'Đăng nhập'}
                {user?.role === 'admin' && unreadActivities > 0 && <span className="tab-badge">{unreadActivities}</span>}
              </button>
            )}
          </div>
        </header>

        <div className={`content-grid ${activeDocument ? 'with-source' : ''}`}>
          <section className="chat-panel">
            <div className="chat-scroll">
              {messages.length === 0 ? (
                <div className="welcome-state">
                  <div className="welcome-symbol"><DomainIcon size={32} strokeWidth={1.4} /><span /></div>
                  <p className="eyebrow">RAG · {domainMeta[domain].label}</p>
                  <h2>Tra cứu chính xác.<br />Trích dẫn tại nguồn.</h2>
                  <p>Đặt câu hỏi bằng tiếng Việt. Hệ thống truy hồi từ tài liệu đã lập chỉ mục và chỉ trả lời khi có đủ bằng chứng.</p>
                  <div className="suggestion-list">
                    {suggestions[domain].map((suggestion) => (
                      <button key={suggestion} onClick={() => void submit(undefined, suggestion)}><span>{suggestion}</span><ChevronRight size={16} /></button>
                    ))}
                  </div>
                  <div className="grounding-note"><Check size={14} /> Mỗi câu trả lời được gắn với tài liệu và số trang.</div>
                </div>
              ) : (
                <div className="conversation">
                  {messages.map((message) => (
                    <article className={`message ${message.role}`} key={message.id}>
                      <div className="message-avatar">{message.role === 'assistant' ? <BookOpen size={17} /> : <span>NH</span>}</div>
                      <div className="message-body">
                        <div className="message-label">{message.role === 'assistant' ? 'Trợ lý tài liệu' : 'Bạn'}{message.refused && <span className="refusal-label"><AlertCircle size={12} />Thiếu bằng chứng</span>}</div>
                        <div className={`message-content ${loading && !message.content ? 'typing' : ''}`}>
                          {message.content
                            ? (message.role === 'assistant' ? renderCitedText(message.content, message.citations) : message.content)
                            : <><i /><i /><i /></>}
                        </div>
                        {message.citations.length > 0 && (
                          <div className="citation-row">
                            {message.citations.map((citation, index) => (
                              <button
                                className="citation"
                                key={`${citation.node_id}-${index}`}
                                onClick={() => openCitation(citation)}
                                title={`${citation.filename ?? 'Tài liệu'} · ${citation.title ?? ''}`.trim()}
                              >
                                <FileText size={14} />
                                <span>
                                  [{index + 1}] {citation.title ? citation.title.slice(0, 40) : (citation.filename ?? `Nguồn ${index + 1}`)}
                                </span>
                                <small>tr.{citation.page_start ?? '—'}</small>
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    </article>
                  ))}
                  <div ref={endRef} />
                </div>
              )}
            </div>

            <div className="composer-wrap">
              <form className="composer" onSubmit={submit}>
                <textarea
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' && !event.shiftKey) {
                      event.preventDefault()
                      void submit()
                    }
                  }}
                  placeholder={`Hỏi về ${domainMeta[domain].label.toLowerCase()}...`}
                  rows={2}
                  disabled={loading}
                  aria-label="Câu hỏi"
                />
                <div className="composer-bottom">
                  <span><span className="tiny-status" />Chỉ dùng tài liệu đã lập chỉ mục</span>
                  {loading ? (
                    <button
                      type="button"
                      className="send-button"
                      onClick={cancelActiveStream}
                      aria-label="Dừng trả lời"
                      title="Dừng trả lời"
                    >
                      <Square size={16} />
                    </button>
                  ) : (
                    <button type="submit" className="send-button" disabled={!query.trim()} aria-label="Gửi câu hỏi">
                      <Send size={18} />
                    </button>
                  )}
                </div>
              </form>
              <p className="composer-hint">Enter để gửi · Shift + Enter để xuống dòng</p>
            </div>
          </section>

          {activeDocument && (
            <aside className="source-panel">
              <div className="source-header">
                <div className="source-title"><FileText size={17} /><div><span>Tài liệu nguồn</span><strong>{activeDocument.name}</strong></div></div>
                <button className="icon-button" onClick={() => setActiveDocument(null)} aria-label="Đóng PDF"><PanelRightClose size={18} /></button>
              </div>
              {activeCitation && (
                <div className="source-context">
                  <span>Đang mở từ trích dẫn</span>
                  <strong>{activeCitation.title ?? 'Phần tài liệu liên quan'}</strong>
                  <small>Trang {activeCitation.page_start ?? '—'}{activeCitation.page_end && activeCitation.page_end !== activeCitation.page_start ? `–${activeCitation.page_end}` : ''}</small>
                  <div className="source-mode-toggle">
                    <button
                      type="button"
                      className={sourceMode === 'highlight' ? 'active' : ''}
                      onClick={() => setSourceMode('highlight')}
                    >
                      Đánh dấu đoạn trích
                    </button>
                    <button
                      type="button"
                      className={sourceMode === 'pdf' ? 'active' : ''}
                      onClick={() => setSourceMode('pdf')}
                    >
                      Toàn bộ PDF
                    </button>
                    {sourceMode === 'highlight' && (
                      <div className="zoom-controls" aria-label="Thu phóng trang PDF">
                        <button type="button" onClick={() => setHighlightZoom((z) => Math.max(80, z - 20))} title="Thu nhỏ">−</button>
                        <span>{highlightZoom}%</span>
                        <button type="button" onClick={() => setHighlightZoom((z) => Math.min(240, z + 20))} title="Phóng to">+</button>
                      </div>
                    )}
                  </div>
                </div>
              )}
              {sourceMode === 'highlight' && activeCitation ? (
                <div className="highlight-scroll">
                  {(() => {
                    const startPage = Math.max(1, activeCitation.page_start ?? activeDocument.page ?? 1)
                    const endPage = Math.min(startPage + 4, Math.max(startPage, activeCitation.page_end ?? startPage))
                    const pages = Array.from({ length: endPage - startPage + 1 }, (_, i) => startPage + i)
                    return pages.map((pageNum) => (
                      <div key={`hl-wrap-${activeDocument.id}-${pageNum}-${activeCitation.node_id ?? ''}`} style={{ width: '100%' }}>
                        {pages.length > 1 && (
                          <div style={{ fontSize: '12px', color: '#64748b', margin: '4px 0 6px', fontWeight: 600 }}>
                            Trang {pageNum}
                          </div>
                        )}
                        <img
                          className="highlight-page-img"
                          style={{ width: `${highlightZoom}%` }}
                          alt={`Trang ${pageNum} có đánh dấu trích dẫn`}
                          src={highlightUrl(
                            activeDocument.id,
                            pageNum,
                            activeCitation.snippet || activeCitation.title || '',
                            activeCitation.title,
                            activeCitation.node_id,
                          )}
                        />
                      </div>
                    ))
                  })()}
                </div>
              ) : (
                <iframe key={`${activeDocument.id}-${activeDocument.page}-${activeCitation?.title ?? ''}`} title={`Xem ${activeDocument.name}`} src={sourceUrl(activeDocument.id, activeDocument.page, activeCitation?.title)} />
              )}
            </aside>
          )}
        </div>
      </main>

      {uploadOpen && (
        <UploadModal
          domain={domain}
          onClose={() => setUploadOpen(false)}
          onUploaded={async () => {
            setUploadOpen(false)
            setNotice('Đã nhận tài liệu. Hệ thống đang lập chỉ mục nền.')
            await refreshData()
          }}
        />
      )}
      {notice && <div className="toast"><Check size={16} /><span>{notice}</span><button onClick={() => setNotice(null)} aria-label="Đóng thông báo"><X size={15} /></button></div>}
    </div>
  )
}

function UploadModal({ domain, onClose, onUploaded }: { domain: Domain; onClose: () => void; onUploaded: () => Promise<void> }) {
  const [file, setFile] = useState<File | null>(null)
  const [targetDomain, setTargetDomain] = useState<Domain>(domain)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const upload = async () => {
    if (!file) return
    setUploading(true)
    setError(null)
    try {
      await uploadDocument(file, targetDomain)
      await onUploaded()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Tải tài liệu thất bại')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section className="upload-modal" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <div className="modal-head"><div><p className="eyebrow">Kho tri thức</p><h2 id="upload-title">Thêm tài liệu mới</h2></div><button className="icon-button" onClick={onClose} aria-label="Đóng"><X size={18} /></button></div>
        <label className={`drop-zone ${file ? 'has-file' : ''}`}>
          <input type="file" accept="application/pdf,.pdf" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
          {file ? <FileText size={30} /> : <Upload size={30} />}
          <strong>{file ? file.name : 'Chọn tệp PDF'}</strong>
          <span>{file ? `${(file.size / 1024 / 1024).toFixed(1)} MB · Sẵn sàng lập chỉ mục` : 'Tối đa 50 MB · Tài liệu PDF có lớp văn bản'}</span>
        </label>
        <div className="modal-domain">
          <label>Miền tri thức</label>
          <div className="domain-switch wide">
            {(Object.keys(domainMeta) as Domain[]).map((item) => {
              const Icon = domainMeta[item].Icon
              return <button key={item} className={targetDomain === item ? 'active' : ''} onClick={() => setTargetDomain(item)}><Icon size={16} />{domainMeta[item].label}</button>
            })}
          </div>
        </div>
        {error && <div className="form-error"><AlertCircle size={15} />{error}</div>}
        <div className="modal-actions"><button className="secondary-button" onClick={onClose}>Hủy</button><button className="primary-button" disabled={!file || uploading} onClick={() => void upload()}>{uploading ? <LoaderCircle className="spin" size={16} /> : <Upload size={16} />}Lập chỉ mục</button></div>
      </section>
    </div>
  )
}

export default App
