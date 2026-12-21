import { useEffect, useState, type FormEvent } from 'react'
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  CheckCheck,
  Edit3,
  Eye,
  FileText,
  GraduationCap,
  LoaderCircle,
  Lock,
  LogOut,
  RefreshCw,
  Scale,
  ShieldCheck,
  Trash2,
  Unlock,
  Upload,
  UserPlus,
  Users,
} from 'lucide-react'
import {
  createStaff,
  deleteDocument,
  deleteStaff,
  getActivities,
  getStaff,
  login,
  markActivitiesRead,
  replaceDocumentFile,
  setStoredToken,
  sourceUrl,
  updateDocumentName,
  updateStaffStatus,
  uploadDocument,
} from '../api'
import type { ActivityLog, DocumentSummary, Domain, UserSummary } from '../types'

interface ManagementViewProps {
  user: UserSummary | null
  documents: DocumentSummary[]
  onAuthenticated: (user: UserSummary) => void
  onLogout: () => void
  onBackToChat: () => void
  onRefreshDocuments: () => Promise<void>
  onUnreadChange: (count: number) => void
  onNotice: (message: string) => void
}

type AdminTab = 'activities' | 'documents' | 'staff'

const actionLabels: Record<string, string> = {
  upload: 'Tải lên',
  delete: 'Xóa tài liệu',
  update: 'Chỉnh sửa',
  create_staff: 'Tạo nhân viên',
  toggle_staff: 'Đổi trạng thái',
  delete_staff: 'Xóa nhân viên',
}

const domainLabels: Record<Domain, string> = {
  phap_luat: 'Pháp luật',
  giao_duc: 'Giáo dục',
}

export function ManagementView({
  user,
  documents,
  onAuthenticated,
  onLogout,
  onBackToChat,
  onRefreshDocuments,
  onUnreadChange,
  onNotice,
}: ManagementViewProps) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [loginError, setLoginError] = useState<string | null>(null)
  const [loggingIn, setLoggingIn] = useState(false)

  // Admin lands on Activities first; Staff lands on Documents by domain first
  const [tab, setTab] = useState<AdminTab>(user?.role === 'admin' ? 'activities' : 'documents')
  const [selectedDomain, setSelectedDomain] = useState<Domain>('phap_luat')
  const [activities, setActivities] = useState<ActivityLog[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [staffOnlyFilter, setStaffOnlyFilter] = useState(true)
  const [staffList, setStaffList] = useState<UserSummary[]>([])
  const [previewDoc, setPreviewDoc] = useState<DocumentSummary | null>(null)

  // Staff creation form
  const [newUsername, setNewUsername] = useState('')
  const [newDisplayName, setNewDisplayName] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Upload state
  const [uploadFile, setUploadFile] = useState<File | null>(null)

  useEffect(() => {
    if (!user) return
    setTab(user.role === 'admin' ? 'activities' : 'documents')
  }, [user?.id, user?.role])

  const loadAdminData = async () => {
    if (user?.role !== 'admin') return
    try {
      const [activityRes, staffRes] = await Promise.all([
        getActivities(staffOnlyFilter),
        getStaff(),
      ])
      setActivities(activityRes.items)
      setUnreadCount(activityRes.unread_count)
      onUnreadChange(activityRes.unread_count)
      setStaffList(staffRes)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể tải dữ liệu quản trị')
    }
  }

  useEffect(() => {
    if (user?.role === 'admin') {
      void loadAdminData()
    }
  }, [user?.id, user?.role, staffOnlyFilter])

  const handleLogin = async (event: FormEvent) => {
    event.preventDefault()
    setLoginError(null)
    setLoggingIn(true)
    try {
      const res = await login(username.trim(), password)
      setStoredToken(res.access_token)
      onAuthenticated(res.user)
      setPassword('')
    } catch (cause) {
      setLoginError(cause instanceof Error ? cause.message : 'Đăng nhập thất bại')
    } finally {
      setLoggingIn(false)
    }
  }

  const handleUpload = async () => {
    if (!uploadFile) return
    setBusy(true)
    setError(null)
    try {
      await uploadDocument(uploadFile, selectedDomain)
      setUploadFile(null)
      onNotice('Đã tải lên tài liệu. Hệ thống đang lập chỉ mục nền.')
      await onRefreshDocuments()
      if (user?.role === 'admin') await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Tải lên thất bại')
    } finally {
      setBusy(false)
    }
  }

  const handleDeleteDoc = async (doc: DocumentSummary) => {
    if (!window.confirm(`Xóa tài liệu "${doc.filename}" khỏi kho dữ liệu?`)) return
    setBusy(true)
    setError(null)
    try {
      await deleteDocument(doc.id)
      if (previewDoc?.id === doc.id) setPreviewDoc(null)
      onNotice(`Đã xóa tài liệu "${doc.filename}".`)
      await onRefreshDocuments()
      if (user?.role === 'admin') await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể xóa tài liệu')
    } finally {
      setBusy(false)
    }
  }

  const handleRenameDoc = async (doc: DocumentSummary) => {
    const nextName = window.prompt('Nhập tên hiển thị mới cho tệp PDF:', doc.filename)
    if (!nextName || !nextName.trim() || nextName.trim() === doc.filename) return
    setBusy(true)
    setError(null)
    try {
      await updateDocumentName(doc.id, nextName.trim())
      onNotice('Đã cập nhật tên tài liệu.')
      await onRefreshDocuments()
      await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể chỉnh sửa tài liệu')
    } finally {
      setBusy(false)
    }
  }

  const handleReplaceDoc = async (doc: DocumentSummary, file: File) => {
    setBusy(true)
    setError(null)
    try {
      await replaceDocumentFile(doc.id, file)
      onNotice(`Đang thay thế và lập chỉ mục lại "${doc.filename}".`)
      await onRefreshDocuments()
      await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể thay thế tệp PDF')
    } finally {
      setBusy(false)
    }
  }

  const handleCreateStaff = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await createStaff({
        username: newUsername.trim(),
        display_name: newDisplayName.trim(),
        password: newPassword,
      })
      setNewUsername('')
      setNewDisplayName('')
      setNewPassword('')
      onNotice('Đã tạo tài khoản nhân viên mới.')
      await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể tạo tài khoản')
    } finally {
      setBusy(false)
    }
  }

  const handleToggleStaff = async (staff: UserSummary) => {
    setBusy(true)
    setError(null)
    try {
      await updateStaffStatus(staff.id, !staff.is_active)
      onNotice(staff.is_active ? `Đã khóa tài khoản ${staff.username}.` : `Đã mở khóa tài khoản ${staff.username}.`)
      await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể đổi trạng thái')
    } finally {
      setBusy(false)
    }
  }

  const handleDeleteStaff = async (staff: UserSummary) => {
    if (!window.confirm(`Xóa tài khoản nhân viên "${staff.username}"?`)) return
    setBusy(true)
    setError(null)
    try {
      await deleteStaff(staff.id)
      onNotice(`Đã xóa tài khoản ${staff.username}.`)
      await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể xóa tài khoản')
    } finally {
      setBusy(false)
    }
  }

  const handleMarkRead = async () => {
    await markActivitiesRead()
    await loadAdminData()
    onNotice('Đã đánh dấu toàn bộ hoạt động là đã đọc.')
  }

  if (!user) {
    return (
      <div className="manage-shell login-wrap">
        <form className="login-card" onSubmit={handleLogin}>
          <div className="login-head">
            <div className="brand-mark"><ShieldCheck size={22} /></div>
            <div>
              <p className="eyebrow">Quản trị kho tri thức</p>
              <h1>Đăng nhập Admin / Nhân viên</h1>
            </div>
          </div>
          <p className="login-desc">
            Đăng nhập để thêm, xóa hoặc chỉnh sửa tài liệu trong hệ thống. Người dùng hỏi đáp không cần đăng nhập.
          </p>
          <label className="field-label">
            Tên đăng nhập
            <input
              type="text"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              placeholder="Ví dụ: admin"
              required
              autoFocus
            />
          </label>
          <label className="field-label">
            Mật khẩu
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Nhập mật khẩu"
              required
            />
          </label>
          {loginError && <div className="form-error"><AlertCircle size={15} />{loginError}</div>}
          <div className="login-actions">
            <button type="button" className="secondary-button" onClick={onBackToChat}>
              <ArrowLeft size={16} /> Quay lại hỏi đáp
            </button>
            <button type="submit" className="primary-button" disabled={loggingIn}>
              {loggingIn ? <LoaderCircle className="spin" size={16} /> : <ShieldCheck size={16} />}
              Đăng nhập
            </button>
          </div>
        </form>
      </div>
    )
  }

  const isAdmin = user.role === 'admin'
  const domainDocuments = documents.filter((doc) => doc.domain === selectedDomain)

  return (
    <div className="manage-shell">
      <header className="manage-topbar">
        <div className="manage-title-group">
          <button className="secondary-button" onClick={onBackToChat}>
            <ArrowLeft size={16} /> Hỏi đáp
          </button>
          <div>
            <span className="eyebrow">{isAdmin ? 'Bảng điều khiển Admin' : 'Không gian Nhân viên'}</span>
            <h1>{isAdmin ? 'Quản lý hệ thống & tài liệu' : 'Quản lý tài liệu theo chủ đề'}</h1>
          </div>
        </div>
        <div className="manage-user-bar">
          <div className="user-pill">
            <ShieldCheck size={15} />
            <strong>{user.display_name}</strong>
            <span className={`role-badge ${user.role}`}>{isAdmin ? 'Admin' : 'Staff'}</span>
          </div>
          <button className="secondary-button" onClick={onLogout}>
            <LogOut size={15} /> Đăng xuất
          </button>
        </div>
      </header>

      {isAdmin && (
        <div className="manage-tabs">
          <button className={tab === 'activities' ? 'active' : ''} onClick={() => setTab('activities')}>
            <Activity size={16} /> Hoạt động
            {unreadCount > 0 && <span className="tab-badge">{unreadCount}</span>}
          </button>
          <button className={tab === 'documents' ? 'active' : ''} onClick={() => setTab('documents')}>
            <FileText size={16} /> Quản lý file ({documents.length})
          </button>
          <button className={tab === 'staff' ? 'active' : ''} onClick={() => setTab('staff')}>
            <Users size={16} /> Nhân viên ({staffList.length})
          </button>
        </div>
      )}

      {error && (
        <div className="form-error manage-error">
          <AlertCircle size={15} /> {error}
          <button type="button" onClick={() => setError(null)} style={{ marginLeft: 'auto', background: 'none', border: 0, cursor: 'pointer' }}>×</button>
        </div>
      )}

      {isAdmin && tab === 'activities' && (
        <section className="manage-card">
          <div className="card-head">
            <div>
              <h2>Hoạt động gần đây</h2>
              <p>Theo dõi thao tác thêm, xóa, chỉnh sửa tài liệu của nhân viên theo thời gian thực.</p>
            </div>
            <div className="card-actions">
              <label className="toggle-label">
                <input
                  type="checkbox"
                  checked={staffOnlyFilter}
                  onChange={(event) => setStaffOnlyFilter(event.target.checked)}
                />
                Chỉ nhân viên
              </label>
              <button className="secondary-button" onClick={() => void loadAdminData()}>
                <RefreshCw size={15} /> Làm mới
              </button>
              <button className="primary-button" onClick={() => void handleMarkRead()} disabled={unreadCount === 0}>
                <CheckCheck size={15} /> Đánh dấu đã đọc
              </button>
            </div>
          </div>

          <div className="table-wrap">
            <table className="manage-table">
              <thead>
                <tr>
                  <th>Thời gian</th>
                  <th>Người thực hiện</th>
                  <th>Hành động</th>
                  <th>Đối tượng</th>
                  <th>Chủ đề</th>
                  <th>Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                {activities.length === 0 && (
                  <tr><td colSpan={6} className="empty-cell">Chưa có hoạt động nào được ghi nhận.</td></tr>
                )}
                {activities.map((item) => (
                  <tr key={item.id} className={!item.is_read && item.actor_role === 'staff' ? 'unread-row' : ''}>
                    <td>{new Date(item.created_at).toLocaleString('vi-VN')}</td>
                    <td>
                      <strong>{item.actor_username}</strong>{' '}
                      <span className={`role-badge ${item.actor_role}`}>{item.actor_role === 'admin' ? 'Admin' : 'Staff'}</span>
                    </td>
                    <td><span className={`action-badge ${item.action}`}>{actionLabels[item.action] ?? item.action}</span></td>
                    <td>{item.target_name}</td>
                    <td>{item.domain ? domainLabels[item.domain as Domain] ?? item.domain : '—'}</td>
                    <td>{item.details ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {(!isAdmin || tab === 'documents') && (
        <div className={`manage-docs-layout ${previewDoc ? 'with-preview' : ''}`}>
          <section className="manage-card">
            <div className="card-head">
              <div className="domain-switch wide">
                <button className={selectedDomain === 'phap_luat' ? 'active' : ''} onClick={() => setSelectedDomain('phap_luat')}>
                  <Scale size={16} /> Pháp luật ({documents.filter((d) => d.domain === 'phap_luat').length})
                </button>
                <button className={selectedDomain === 'giao_duc' ? 'active' : ''} onClick={() => setSelectedDomain('giao_duc')}>
                  <GraduationCap size={16} /> Giáo dục ({documents.filter((d) => d.domain === 'giao_duc').length})
                </button>
              </div>
              <div className="upload-inline">
                <label className="secondary-button file-picker">
                  <Upload size={15} /> {uploadFile ? uploadFile.name : 'Chọn PDF'}
                  <input
                    type="file"
                    accept="application/pdf,.pdf"
                    onChange={(event) => setUploadFile(event.target.files?.[0] ?? null)}
                    hidden
                  />
                </label>
                <button className="primary-button" disabled={!uploadFile || busy} onClick={() => void handleUpload()}>
                  {busy ? <LoaderCircle className="spin" size={15} /> : <Upload size={15} />} Tải lên
                </button>
              </div>
            </div>

            <div className="table-wrap">
              <table className="manage-table">
                <thead>
                  <tr>
                    <th>Tên tệp PDF</th>
                    <th>Số trang</th>
                    <th>Trạng thái</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {domainDocuments.length === 0 && (
                    <tr><td colSpan={4} className="empty-cell">Chưa có tài liệu nào trong chủ đề này.</td></tr>
                  )}
                  {domainDocuments.map((doc) => (
                    <tr key={doc.id}>
                      <td>
                        <strong>{doc.filename}</strong>
                        <div className="doc-id-sub">ID: {doc.id}</div>
                      </td>
                      <td>{doc.total_pages || '—'}</td>
                      <td>
                        <span className={`status-pill ${doc.status}`}>
                          {doc.status === 'ready' ? 'Sẵn sàng' : doc.status === 'processing' ? 'Đang xử lý' : 'Lỗi'}
                        </span>
                      </td>
                      <td>
                        <div className="row-btns">
                          <button className="icon-chip" title="Xem PDF" onClick={() => setPreviewDoc(doc)}>
                            <Eye size={14} /> Xem
                          </button>
                          {isAdmin && (
                            <>
                              <button className="icon-chip" title="Đổi tên hiển thị" onClick={() => void handleRenameDoc(doc)}>
                                <Edit3 size={14} /> Sửa tên
                              </button>
                              <label className="icon-chip" title="Thay thế file PDF">
                                <Upload size={14} /> Thay file
                                <input
                                  type="file"
                                  accept="application/pdf,.pdf"
                                  hidden
                                  onChange={(event) => {
                                    const next = event.target.files?.[0]
                                    if (next) void handleReplaceDoc(doc, next)
                                    event.target.value = ''
                                  }}
                                />
                              </label>
                            </>
                          )}
                          <button className="icon-chip danger" title="Xóa tài liệu" onClick={() => void handleDeleteDoc(doc)} disabled={busy}>
                            <Trash2 size={14} /> Xóa
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {previewDoc && (
            <aside className="manage-card preview-card">
              <div className="card-head">
                <strong>{previewDoc.filename}</strong>
                <button className="secondary-button" onClick={() => setPreviewDoc(null)}>Đóng</button>
              </div>
              <iframe title={`Xem ${previewDoc.filename}`} src={sourceUrl(previewDoc.id, 1)} className="manage-pdf-frame" />
            </aside>
          )}
        </div>
      )}

      {isAdmin && tab === 'staff' && (
        <div className="manage-staff-grid">
          <section className="manage-card">
            <h2>Tạo tài khoản nhân viên</h2>
            <form className="staff-form" onSubmit={handleCreateStaff}>
              <label className="field-label">
                Tên đăng nhập
                <input
                  value={newUsername}
                  onChange={(event) => setNewUsername(event.target.value)}
                  placeholder="vd: staff01 (tối thiểu 3 ký tự)"
                  pattern="[a-zA-Z0-9._-]+"
                  minLength={3}
                  required
                />
              </label>
              <label className="field-label">
                Họ tên hiển thị
                <input
                  value={newDisplayName}
                  onChange={(event) => setNewDisplayName(event.target.value)}
                  placeholder="vd: Nguyễn Văn A"
                  required
                />
              </label>
              <label className="field-label">
                Mật khẩu
                <input
                  type="password"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  placeholder="Tối thiểu 6 ký tự"
                  minLength={6}
                  required
                />
              </label>
              <button type="submit" className="primary-button" disabled={busy}>
                <UserPlus size={16} /> Tạo nhân viên
              </button>
            </form>
          </section>

          <section className="manage-card">
            <h2>Danh sách nhân viên ({staffList.length})</h2>
            <div className="table-wrap">
              <table className="manage-table">
                <thead>
                  <tr>
                    <th>Tài khoản</th>
                    <th>Họ tên</th>
                    <th>Trạng thái</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {staffList.length === 0 && (
                    <tr><td colSpan={4} className="empty-cell">Chưa có tài khoản nhân viên nào.</td></tr>
                  )}
                  {staffList.map((staff) => (
                    <tr key={staff.id}>
                      <td><strong>{staff.username}</strong></td>
                      <td>{staff.display_name}</td>
                      <td>
                        <span className={`status-pill ${staff.is_active ? 'ready' : 'error'}`}>
                          {staff.is_active ? 'Hoạt động' : 'Đã khóa'}
                        </span>
                      </td>
                      <td>
                        <div className="row-btns">
                          <button className="icon-chip" onClick={() => void handleToggleStaff(staff)} disabled={busy}>
                            {staff.is_active ? <><Lock size={14} /> Khóa</> : <><Unlock size={14} /> Mở</>}
                          </button>
                          <button className="icon-chip danger" onClick={() => void handleDeleteStaff(staff)} disabled={busy}>
                            <Trash2 size={14} /> Xóa
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
