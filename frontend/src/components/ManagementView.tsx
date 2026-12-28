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
  Plus,
  RefreshCw,
  RotateCcw,
  Scale,
  ShieldCheck,
  Tag,
  Trash2,
  Unlock,
  Upload,
  UserCheck,
  UserPlus,
  Users,
} from 'lucide-react'
import {
  createMember,
  createStaff,
  deleteDocument,
  deleteMember,
  deleteStaff,
  getActivities,
  getLabels,
  getMembers,
  getStaff,
  getTrashDocuments,
  login,
  markActivitiesRead,
  permanentDeleteDocument,
  replaceDocumentFile,
  restoreDocument,
  setStoredToken,
  sourceUrl,
  updateDocumentLabels,
  updateDocumentName,
  updateMemberLabels,
  updateMemberStatus,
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

type ManageTab = 'activities' | 'documents' | 'members' | 'staff'

const actionLabels: Record<string, string> = {
  upload: 'Tải lên',
  delete: 'Chuyển thùng rác',
  restore: 'Khôi phục',
  permanent_delete: 'Xóa vĩnh viễn',
  update: 'Chỉnh sửa',
  create_staff: 'Tạo Staff',
  toggle_staff: 'Khóa/Mở Staff',
  delete_staff: 'Xóa Staff',
  create_member: 'Tạo Member',
  update_member: 'Sửa nhãn Member',
  toggle_member: 'Khóa/Mở Member',
  delete_member: 'Xóa Member',
}

const domainLabels: Record<Domain, string> = {
  phap_luat: 'Pháp luật',
  giao_duc: 'Giáo dục',
}

function LabelPicker({
  available,
  selected,
  onChange,
  allowAll = true,
  onAddCustom,
}: {
  available: string[]
  selected: string[]
  onChange: (next: string[]) => void
  allowAll?: boolean
  onAddCustom: (label: string) => void
}) {
  const [custom, setCustom] = useState('')
  const options = allowAll
    ? available
    : available.filter((label) => label.toLowerCase() !== 'all')

  const toggle = (label: string) => {
    const isAll = label.toLowerCase() === 'all'
    const exists = selected.some((item) => item.toLowerCase() === label.toLowerCase())
    if (allowAll && isAll) {
      // Selecting "All" automatically clears all other labels
      onChange(exists ? [] : ['All'])
      return
    }
    const withoutAll = allowAll
      ? selected.filter((item) => item.toLowerCase() !== 'all')
      : selected
    if (exists) {
      onChange(withoutAll.filter((item) => item.toLowerCase() !== label.toLowerCase()))
    } else {
      onChange([...withoutAll, label])
    }
  }

  const addCustom = () => {
    const cleaned = custom.trim().replace(/\s+/g, ' ')
    if (!cleaned) return
    if (!allowAll && cleaned.toLowerCase() === 'all') return
    onAddCustom(cleaned)
    if (allowAll && cleaned.toLowerCase() === 'all') {
      onChange(['All'])
    } else {
      const withoutAll = allowAll
        ? selected.filter((item) => item.toLowerCase() !== 'all')
        : selected
      if (!withoutAll.some((item) => item.toLowerCase() === cleaned.toLowerCase())) {
        onChange([...withoutAll, cleaned])
      }
    }
    setCustom('')
  }

  return (
    <div className="label-picker">
      <div className="label-chip-row">
        {options.map((label) => {
          const checked = selected.some((item) => item.toLowerCase() === label.toLowerCase())
          return (
            <button
              type="button"
              key={label}
              className={`label-chip ${checked ? 'is-selected' : ''} ${label.toLowerCase() === 'all' ? 'is-all' : ''}`}
              onClick={() => toggle(label)}
            >
              <Tag size={12} /> {label}
            </button>
          )
        })}
      </div>
      <div className="label-custom-row">
        <input
          type="text"
          value={custom}
          onChange={(event) => setCustom(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault()
              addCustom()
            }
          }}
          placeholder="Thêm nhãn mới (vd: HR, KeToan...)"
        />
        <button type="button" className="icon-chip" onClick={addCustom}>
          <Plus size={13} /> Thêm nhãn
        </button>
      </div>
    </div>
  )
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

  const [tab, setTab] = useState<ManageTab>(user?.role === 'admin' ? 'activities' : 'documents')
  const [selectedDomain, setSelectedDomain] = useState<Domain>('phap_luat')
  const [showTrash, setShowTrash] = useState(false)
  const [trashDocs, setTrashDocs] = useState<DocumentSummary[]>([])
  const [allLabels, setAllLabels] = useState<string[]>(['All', 'HR', 'KeToan', 'KyThuat'])

  const [activities, setActivities] = useState<ActivityLog[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [staffOnlyFilter, setStaffOnlyFilter] = useState(true)
  const [staffList, setStaffList] = useState<UserSummary[]>([])
  const [memberList, setMemberList] = useState<UserSummary[]>([])
  const [previewDoc, setPreviewDoc] = useState<DocumentSummary | null>(null)

  // Upload state
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadLabels, setUploadLabels] = useState<string[]>(['All'])

  // Editing labels modal
  const [editingDoc, setEditingDoc] = useState<DocumentSummary | null>(null)
  const [editingDocLabels, setEditingDocLabels] = useState<string[]>([])
  const [editingMember, setEditingMember] = useState<UserSummary | null>(null)
  const [editingMemberLabels, setEditingMemberLabels] = useState<string[]>([])

  // Staff / Member creation forms
  const [newUsername, setNewUsername] = useState('')
  const [newDisplayName, setNewDisplayName] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [memberUsername, setMemberUsername] = useState('')
  const [memberDisplayName, setMemberDisplayName] = useState('')
  const [memberPassword, setMemberPassword] = useState('')
  const [memberLabels, setMemberLabels] = useState<string[]>([])

  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const registerCustomLabel = (label: string) => {
    setAllLabels((prev) =>
      prev.some((item) => item.toLowerCase() === label.toLowerCase()) ? prev : [...prev, label],
    )
  }

  useEffect(() => {
    if (!user) return
    setTab(user.role === 'admin' ? 'activities' : 'documents')
  }, [user?.id, user?.role])

  const loadSharedData = async () => {
    if (!user || (user.role !== 'admin' && user.role !== 'staff')) return
    try {
      const [labelsRes, trashRes, membersRes] = await Promise.all([
        getLabels(),
        getTrashDocuments(),
        getMembers(),
      ])
      setAllLabels((prev) => {
        const merged = new Set([...prev, ...labelsRes])
        return ['All', ...Array.from(merged).filter((l) => l.toLowerCase() !== 'all')]
      })
      setTrashDocs(trashRes)
      setMemberList(membersRes)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể tải dữ liệu quản lý')
    }
  }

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
    if (user?.role === 'admin' || user?.role === 'staff') {
      void loadSharedData()
    }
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
      const finalLabels = uploadLabels.length > 0 ? uploadLabels : ['All']
      await uploadDocument(uploadFile, selectedDomain, finalLabels)
      setUploadFile(null)
      setUploadLabels(['All'])
      onNotice('Đã tải lên tài liệu. Hệ thống đang lập chỉ mục nền.')
      await Promise.all([onRefreshDocuments(), loadSharedData()])
      if (user?.role === 'admin') await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Tải lên thất bại')
    } finally {
      setBusy(false)
    }
  }

  const handleSoftDeleteDoc = async (doc: DocumentSummary) => {
    if (!window.confirm(`Chuyển "${doc.filename}" vào Thùng rác? Tài liệu sẽ tạm ẩn khỏi tìm kiếm và có thể khôi phục sau.`)) return
    setBusy(true)
    setError(null)
    try {
      await deleteDocument(doc.id)
      if (previewDoc?.id === doc.id) setPreviewDoc(null)
      onNotice(`Đã chuyển "${doc.filename}" vào Thùng rác.`)
      await Promise.all([onRefreshDocuments(), loadSharedData()])
      if (user?.role === 'admin') await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể chuyển tài liệu vào thùng rác')
    } finally {
      setBusy(false)
    }
  }

  const handleRestoreDoc = async (doc: DocumentSummary) => {
    setBusy(true)
    setError(null)
    try {
      await restoreDocument(doc.id)
      onNotice(`Đã khôi phục "${doc.filename}".`)
      await Promise.all([onRefreshDocuments(), loadSharedData()])
      if (user?.role === 'admin') await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể khôi phục tài liệu')
    } finally {
      setBusy(false)
    }
  }

  const handlePermanentDeleteDoc = async (doc: DocumentSummary) => {
    if (!window.confirm(`XÓA VĨNH VIỄN "${doc.filename}"? Hành động này không thể hoàn tác!`)) return
    setBusy(true)
    setError(null)
    try {
      await permanentDeleteDocument(doc.id)
      onNotice(`Đã xóa vĩnh viễn "${doc.filename}".`)
      await Promise.all([onRefreshDocuments(), loadSharedData()])
      await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể xóa vĩnh viễn')
    } finally {
      setBusy(false)
    }
  }

  const handleSaveDocLabels = async () => {
    if (!editingDoc) return
    setBusy(true)
    setError(null)
    try {
      const next = editingDocLabels.length > 0 ? editingDocLabels : ['All']
      await updateDocumentLabels(editingDoc.id, next)
      setEditingDoc(null)
      onNotice('Đã cập nhật nhãn truy cập tài liệu.')
      await Promise.all([onRefreshDocuments(), loadSharedData()])
      if (user?.role === 'admin') await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể cập nhật nhãn')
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

  const handleCreateMember = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await createMember({
        username: memberUsername.trim(),
        display_name: memberDisplayName.trim(),
        password: memberPassword,
        labels: memberLabels,
      })
      setMemberUsername('')
      setMemberDisplayName('')
      setMemberPassword('')
      setMemberLabels([])
      onNotice('Đã tạo tài khoản nhân viên (Member).')
      await loadSharedData()
      if (user?.role === 'admin') await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể tạo tài khoản member')
    } finally {
      setBusy(false)
    }
  }

  const handleSaveMemberLabels = async () => {
    if (!editingMember) return
    setBusy(true)
    setError(null)
    try {
      await updateMemberLabels(editingMember.id, editingMemberLabels)
      setEditingMember(null)
      onNotice('Đã cập nhật nhãn cho member.')
      await loadSharedData()
      if (user?.role === 'admin') await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể cập nhật nhãn member')
    } finally {
      setBusy(false)
    }
  }

  const handleToggleMember = async (member: UserSummary) => {
    setBusy(true)
    try {
      await updateMemberStatus(member.id, !member.is_active)
      await loadSharedData()
      if (user?.role === 'admin') await loadAdminData()
    } finally {
      setBusy(false)
    }
  }

  const handleDeleteMember = async (member: UserSummary) => {
    if (!window.confirm(`Xóa tài khoản member "${member.username}"?`)) return
    setBusy(true)
    try {
      await deleteMember(member.id)
      onNotice(`Đã xóa member ${member.username}.`)
      await loadSharedData()
      if (user?.role === 'admin') await loadAdminData()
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
      onNotice('Đã tạo tài khoản Staff mới.')
      await loadAdminData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể tạo tài khoản')
    } finally {
      setBusy(false)
    }
  }

  const handleToggleStaff = async (staff: UserSummary) => {
    setBusy(true)
    try {
      await updateStaffStatus(staff.id, !staff.is_active)
      await loadAdminData()
    } finally {
      setBusy(false)
    }
  }

  const handleDeleteStaff = async (staff: UserSummary) => {
    if (!window.confirm(`Xóa tài khoản Staff "${staff.username}"?`)) return
    setBusy(true)
    try {
      await deleteStaff(staff.id)
      await loadAdminData()
    } finally {
      setBusy(false)
    }
  }

  if (!user) {
    return (
      <div className="manage-shell login-wrap">
        <form className="login-card" onSubmit={handleLogin}>
          <div className="login-head">
            <div className="brand-mark"><ShieldCheck size={22} /></div>
            <div>
              <p className="eyebrow">Cổng nội bộ doanh nghiệp</p>
              <h1>Đăng nhập hệ thống</h1>
            </div>
          </div>
          <p className="login-desc">
            Đăng nhập bằng tài khoản <strong>Admin</strong>, <strong>Staff</strong> hoặc <strong>Member</strong> để tra cứu tài liệu nội bộ theo nhãn được cấp quyền.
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
  const domainDocuments = (showTrash ? trashDocs : documents).filter((doc) => doc.domain === selectedDomain)

  return (
    <div className="manage-shell">
      <header className="manage-topbar">
        <div className="manage-title-group">
          <button className="secondary-button" onClick={onBackToChat}>
            <ArrowLeft size={16} /> Hỏi đáp
          </button>
          <div>
            <span className="eyebrow">{isAdmin ? 'Bảng điều khiển Admin' : 'Không gian Staff'}</span>
            <h1>{isAdmin ? 'Quản lý hệ thống & phân quyền' : 'Quản lý tài liệu & Member'}</h1>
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

      <div className="manage-tabs">
        {isAdmin && (
          <button className={tab === 'activities' ? 'active' : ''} onClick={() => setTab('activities')}>
            <Activity size={16} /> Hoạt động
            {unreadCount > 0 && <span className="tab-badge">{unreadCount}</span>}
          </button>
        )}
        <button className={tab === 'documents' ? 'active' : ''} onClick={() => setTab('documents')}>
          <FileText size={16} /> Tài liệu ({documents.length})
        </button>
        <button className={tab === 'members' ? 'active' : ''} onClick={() => setTab('members')}>
          <UserCheck size={16} /> Member ({memberList.length})
        </button>
        {isAdmin && (
          <button className={tab === 'staff' ? 'active' : ''} onClick={() => setTab('staff')}>
            <Users size={16} /> Staff ({staffList.length})
          </button>
        )}
      </div>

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
              <p>Theo dõi thao tác thêm, xóa, khôi phục, phân quyền tài liệu và quản lý Member.</p>
            </div>
            <div className="card-actions">
              <label className="toggle-label">
                <input type="checkbox" checked={staffOnlyFilter} onChange={(e) => setStaffOnlyFilter(e.target.checked)} />
                Chỉ Staff
              </label>
              <button className="secondary-button" onClick={() => void loadAdminData()}>
                <RefreshCw size={15} /> Làm mới
              </button>
              <button className="primary-button" onClick={() => void markActivitiesRead().then(loadAdminData)} disabled={unreadCount === 0}>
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
                  <tr><td colSpan={6} className="empty-cell">Chưa có hoạt động nào.</td></tr>
                )}
                {activities.map((item) => (
                  <tr key={item.id} className={!item.is_read && item.actor_role === 'staff' ? 'unread-row' : ''}>
                    <td>{new Date(item.created_at).toLocaleString('vi-VN')}</td>
                    <td><strong>{item.actor_username}</strong> <span className={`role-badge ${item.actor_role}`}>{item.actor_role}</span></td>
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

      {tab === 'documents' && (
        <div className={`manage-docs-layout ${previewDoc ? 'with-preview' : ''}`}>
          <section className="manage-card">
            <div className="card-head">
              <div className="domain-switch wide">
                <button className={selectedDomain === 'phap_luat' ? 'active' : ''} onClick={() => setSelectedDomain('phap_luat')}>
                  <Scale size={16} /> Pháp luật
                </button>
                <button className={selectedDomain === 'giao_duc' ? 'active' : ''} onClick={() => setSelectedDomain('giao_duc')}>
                  <GraduationCap size={16} /> Giáo dục
                </button>
              </div>
              <button
                type="button"
                className={`secondary-button ${showTrash ? 'is-trash-active' : ''}`}
                onClick={() => setShowTrash(!showTrash)}
              >
                <Trash2 size={15} /> {showTrash ? 'Quay lại tài liệu' : `Thùng rác (${trashDocs.length})`}
              </button>
            </div>

            {!showTrash && (
              <div className="upload-panel">
                <div className="upload-inline">
                  <label className="secondary-button file-picker">
                    <Upload size={15} /> {uploadFile ? uploadFile.name : 'Chọn tệp PDF'}
                    <input type="file" accept="application/pdf,.pdf" onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)} hidden />
                  </label>
                  <button className="primary-button" disabled={!uploadFile || busy} onClick={() => void handleUpload()}>
                    {busy ? <LoaderCircle className="spin" size={15} /> : <Upload size={15} />} Tải lên
                  </button>
                </div>
                <div className="upload-labels-box">
                  <small>Gán nhãn quyền truy cập (chọn <strong>All</strong> sẽ tự bỏ chọn mọi nhãn khác):</small>
                  <LabelPicker
                    available={allLabels}
                    selected={uploadLabels}
                    onChange={setUploadLabels}
                    allowAll
                    onAddCustom={registerCustomLabel}
                  />
                </div>
              </div>
            )}

            <div className="table-wrap">
              <table className="manage-table">
                <thead>
                  <tr>
                    <th>Tên tệp PDF</th>
                    <th>Nhãn truy cập</th>
                    <th>Trạng thái</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {domainDocuments.length === 0 && (
                    <tr><td colSpan={4} className="empty-cell">{showTrash ? 'Thùng rác đang trống.' : 'Chưa có tài liệu nào.'}</td></tr>
                  )}
                  {domainDocuments.map((doc) => (
                    <tr key={doc.id}>
                      <td>
                        <strong>{doc.filename}</strong>
                        <div className="doc-id-sub">
                          {doc.total_pages || '—'} trang{showTrash && doc.deleted_by ? ` · Xóa bởi ${doc.deleted_by}` : ''}
                        </div>
                      </td>
                      <td>
                        <div className="badge-group">
                          {(doc.access_labels || ['All']).map((lbl) => (
                            <span key={lbl} className={`access-badge ${lbl.toLowerCase() === 'all' ? 'is-all' : ''}`}>
                              <Tag size={11} /> {lbl}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td>
                        <span className={`status-pill ${showTrash ? 'error' : doc.status}`}>
                          {showTrash ? 'Đã xóa tạm' : doc.status === 'ready' ? 'Sẵn sàng' : doc.status === 'processing' ? 'Đang xử lý' : 'Lỗi'}
                        </span>
                      </td>
                      <td>
                        <div className="row-btns">
                          {!showTrash ? (
                            <>
                              <button className="icon-chip" onClick={() => setPreviewDoc(doc)}><Eye size={14} /> Xem</button>
                              <button className="icon-chip" onClick={() => { setEditingDoc(doc); setEditingDocLabels(doc.access_labels ?? ['All']) }}><Tag size={14} /> Nhãn</button>
                              {isAdmin && (
                                <>
                                  <button className="icon-chip" onClick={() => void handleRenameDoc(doc)}><Edit3 size={14} /> Sửa tên</button>
                                  <label className="icon-chip">
                                    <Upload size={14} /> Thay file
                                    <input type="file" accept="application/pdf,.pdf" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) void handleReplaceDoc(doc, f); e.target.value = '' }} />
                                  </label>
                                </>
                              )}
                              <button className="icon-chip danger" onClick={() => void handleSoftDeleteDoc(doc)} disabled={busy}><Trash2 size={14} /> Xóa</button>
                            </>
                          ) : (
                            <>
                              <button className="icon-chip" onClick={() => void handleRestoreDoc(doc)} disabled={busy}><RotateCcw size={14} /> Khôi phục</button>
                              {isAdmin && (
                                <button className="icon-chip danger" onClick={() => void handlePermanentDeleteDoc(doc)} disabled={busy}><Trash2 size={14} /> Xóa vĩnh viễn</button>
                              )}
                            </>
                          )}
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

      {tab === 'members' && (
        <div className="manage-staff-grid">
          <section className="manage-card">
            <h2>Tạo tài khoản Member</h2>
            <form className="staff-form" onSubmit={handleCreateMember}>
              <label className="field-label">
                Tên đăng nhập
                <input value={memberUsername} onChange={(e) => setMemberUsername(e.target.value)} placeholder="vd: nv_hr01" pattern="[a-zA-Z0-9._-]+" minLength={3} required />
              </label>
              <label className="field-label">
                Họ tên hiển thị
                <input value={memberDisplayName} onChange={(e) => setMemberDisplayName(e.target.value)} placeholder="vd: Trần Thị B" required />
              </label>
              <label className="field-label">
                Mật khẩu
                <input type="password" value={memberPassword} onChange={(e) => setMemberPassword(e.target.value)} placeholder="Tối thiểu 6 ký tự" minLength={6} required />
              </label>
              <div className="field-label">
                Nhãn quyền truy cập (có thể chọn nhiều)
                <LabelPicker
                  available={allLabels}
                  selected={memberLabels}
                  onChange={setMemberLabels}
                  allowAll={false}
                  onAddCustom={registerCustomLabel}
                />
              </div>
              <button type="submit" className="primary-button" disabled={busy}>
                <UserPlus size={16} /> Tạo Member
              </button>
            </form>
          </section>

          <section className="manage-card">
            <h2>Danh sách Member ({memberList.length})</h2>
            <div className="table-wrap">
              <table className="manage-table">
                <thead>
                  <tr>
                    <th>Tài khoản</th>
                    <th>Họ tên</th>
                    <th>Nhãn quyền</th>
                    <th>Trạng thái</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {memberList.length === 0 && (
                    <tr><td colSpan={5} className="empty-cell">Chưa có tài khoản member nào.</td></tr>
                  )}
                  {memberList.map((member) => (
                    <tr key={member.id}>
                      <td><strong>{member.username}</strong></td>
                      <td>{member.display_name}</td>
                      <td>
                        <div className="badge-group">
                          {member.labels.length === 0 ? <small className="doc-id-sub">(chỉ xem file All)</small> : member.labels.map((lbl) => (
                            <span key={lbl} className="access-badge"><Tag size={11} /> {lbl}</span>
                          ))}
                        </div>
                      </td>
                      <td><span className={`status-pill ${member.is_active ? 'ready' : 'error'}`}>{member.is_active ? 'Hoạt động' : 'Đã khóa'}</span></td>
                      <td>
                        <div className="row-btns">
                          <button className="icon-chip" onClick={() => { setEditingMember(member); setEditingMemberLabels(member.labels) }}><Tag size={14} /> Nhãn</button>
                          <button className="icon-chip" onClick={() => void handleToggleMember(member)}>{member.is_active ? <><Lock size={14} /> Khóa</> : <><Unlock size={14} /> Mở</>}</button>
                          <button className="icon-chip danger" onClick={() => void handleDeleteMember(member)}><Trash2 size={14} /> Xóa</button>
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

      {isAdmin && tab === 'staff' && (
        <div className="manage-staff-grid">
          <section className="manage-card">
            <h2>Tạo tài khoản Staff</h2>
            <form className="staff-form" onSubmit={handleCreateStaff}>
              <label className="field-label">
                Tên đăng nhập
                <input value={newUsername} onChange={(e) => setNewUsername(e.target.value)} placeholder="vd: staff01" pattern="[a-zA-Z0-9._-]+" minLength={3} required />
              </label>
              <label className="field-label">
                Họ tên hiển thị
                <input value={newDisplayName} onChange={(e) => setNewDisplayName(e.target.value)} placeholder="vd: Nguyễn Văn A" required />
              </label>
              <label className="field-label">
                Mật khẩu
                <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="Tối thiểu 6 ký tự" minLength={6} required />
              </label>
              <button type="submit" className="primary-button" disabled={busy}>
                <UserPlus size={16} /> Tạo Staff
              </button>
            </form>
          </section>

          <section className="manage-card">
            <h2>Danh sách Staff ({staffList.length})</h2>
            <div className="table-wrap">
              <table className="manage-table">
                <thead>
                  <tr><th>Tài khoản</th><th>Họ tên</th><th>Trạng thái</th><th>Thao tác</th></tr>
                </thead>
                <tbody>
                  {staffList.length === 0 && (
                    <tr><td colSpan={4} className="empty-cell">Chưa có tài khoản Staff nào.</td></tr>
                  )}
                  {staffList.map((staff) => (
                    <tr key={staff.id}>
                      <td><strong>{staff.username}</strong></td>
                      <td>{staff.display_name}</td>
                      <td><span className={`status-pill ${staff.is_active ? 'ready' : 'error'}`}>{staff.is_active ? 'Hoạt động' : 'Đã khóa'}</span></td>
                      <td>
                        <div className="row-btns">
                          <button className="icon-chip" onClick={() => void handleToggleStaff(staff)}>{staff.is_active ? <><Lock size={14} /> Khóa</> : <><Unlock size={14} /> Mở</>}</button>
                          <button className="icon-chip danger" onClick={() => void handleDeleteStaff(staff)}><Trash2 size={14} /> Xóa</button>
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

      {editingDoc && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setEditingDoc(null) }}>
          <section className="upload-modal">
            <h2>Sửa nhãn tài liệu</h2>
            <p className="doc-id-sub">{editingDoc.filename} — Chọn <strong>All</strong> để mở cho tất cả (sẽ tự bỏ chọn nhãn khác).</p>
            <LabelPicker available={allLabels} selected={editingDocLabels} onChange={setEditingDocLabels} allowAll onAddCustom={registerCustomLabel} />
            <div className="modal-actions">
              <button className="secondary-button" onClick={() => setEditingDoc(null)}>Hủy</button>
              <button className="primary-button" disabled={busy} onClick={() => void handleSaveDocLabels()}>Lưu nhãn</button>
            </div>
          </section>
        </div>
      )}

      {editingMember && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setEditingMember(null) }}>
          <section className="upload-modal">
            <h2>Sửa nhãn cho {editingMember.display_name}</h2>
            <p className="doc-id-sub">Tài khoản: {editingMember.username}</p>
            <LabelPicker available={allLabels} selected={editingMemberLabels} onChange={setEditingMemberLabels} allowAll={false} onAddCustom={registerCustomLabel} />
            <div className="modal-actions">
              <button className="secondary-button" onClick={() => setEditingMember(null)}>Hủy</button>
              <button className="primary-button" disabled={busy} onClick={() => void handleSaveMemberLabels()}>Lưu nhãn</button>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
