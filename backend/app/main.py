from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import (
    BackgroundTasks,
    Cookie,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse

BACKEND_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_ROOT / ".env")

from app.core.auth import (  # noqa: E402
    create_access_token,
    decode_access_token,
    hash_password,
    make_auth_dependencies,
    verify_password,
)
from app.schemas.api import (  # noqa: E402
    ChatRequest,
    DocumentUpdateRequest,
    HealthResponse,
    LabelsUpdateRequest,
    LoginRequest,
    MemberCreateRequest,
    StaffCreateRequest,
    StaffStatusRequest,
)
from app.db.sqlite_manager import normalize_labels  # noqa: E402
from app.services.document_service import DocumentService  # noqa: E402
from app.services.rag_service import RAGService  # noqa: E402

rag_service = RAGService()
document_service = DocumentService(rag_service.client, rag_service.db)
(
    get_current_user,
    get_optional_user,
    require_admin,
    require_staff_or_admin,
) = make_auth_dependencies(lambda: rag_service.db)


def ensure_default_admin() -> None:
    if not rag_service.db.has_admin():
        username = os.getenv("ADMIN_USERNAME", "admin").strip().lower() or "admin"
        password = os.getenv("ADMIN_PASSWORD", "Admin@123456")
        display_name = (
            os.getenv("ADMIN_DISPLAY_NAME", "Quản trị viên").strip() or "Quản trị viên"
        )
        if not rag_service.db.get_user_by_username(username):
            rag_service.db.create_user(
                user_id=str(uuid4()),
                username=username,
                display_name=display_name,
                password_hash=hash_password(password),
                role="admin",
            )

    demo_accounts = (
        ("staff", "123456", "Nhân viên quản lý", "staff", []),
        ("member1", "123456", "Nhân viên HR", "member", ["HR"]),
        ("member2", "123456", "Nhân viên chung", "member", []),
    )
    for acc_username, acc_password, acc_name, acc_role, acc_labels in demo_accounts:
        if not rag_service.db.get_user_by_username(acc_username):
            rag_service.db.create_user(
                user_id=str(uuid4()),
                username=acc_username,
                display_name=acc_name,
                password_hash=hash_password(acc_password),
                role=acc_role,
                labels=acc_labels,
            )


MAX_UPLOAD_BYTES = 50 * 1024 * 1024


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_default_admin()
    yield
    rag_service.close()


app = FastAPI(
    title="AI Document Chatbot API",
    description="API hỏi đáp tài liệu tiếng Việt sử dụng RAG",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    qdrant_ok = False
    try:
        rag_service.client.get_collections()
        qdrant_ok = True
    except Exception:
        pass
    return HealthResponse(
        status="ok" if qdrant_ok else "degraded",
        qdrant=qdrant_ok,
        database=rag_service.db.count_nodes() >= 0,
        timestamp=datetime.now(timezone.utc),
    )


@app.post("/api/auth/login")
def login(request: LoginRequest, response: Response) -> dict[str, Any]:
    ensure_default_admin()
    user = rag_service.db.get_user_by_username(request.username)
    if not user or not verify_password(request.password, str(user["password_hash"])):
        raise HTTPException(401, "Sai tên đăng nhập hoặc mật khẩu")
    if not user.get("is_active"):
        raise HTTPException(403, "Tài khoản đã bị khóa. Vui lòng liên hệ Admin.")
    safe_user = {k: v for k, v in user.items() if k != "password_hash"}
    token = create_access_token(safe_user)
    response.set_cookie(
        key="vh_rag_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 12,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": safe_user,
    }


@app.post("/api/auth/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(key="vh_rag_token")


@app.get("/api/auth/me")
def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return user


@app.get("/api/admin/staff")
def list_staff(_admin: dict[str, Any] = Depends(require_admin)) -> list[dict[str, Any]]:
    return rag_service.db.list_staff()


@app.post("/api/admin/staff", status_code=201)
def create_staff(
    request: StaffCreateRequest,
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    if rag_service.db.get_user_by_username(request.username):
        raise HTTPException(409, "Tên đăng nhập đã tồn tại")
    staff = rag_service.db.create_user(
        user_id=str(uuid4()),
        username=request.username,
        display_name=request.display_name,
        password_hash=hash_password(request.password),
        role="staff",
    )
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(admin["id"]),
        actor_username=str(admin["username"]),
        actor_role="admin",
        action="create_staff",
        target_type="user",
        target_id=str(staff["id"]),
        target_name=str(staff["username"]),
        details=f"Tạo tài khoản nhân viên: {staff['display_name']}",
    )
    return staff


@app.patch("/api/admin/staff/{user_id}")
def update_staff_status(
    user_id: str,
    request: StaffStatusRequest,
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    updated = rag_service.db.update_user_status(user_id, request.is_active)
    if not updated or updated.get("role") != "staff":
        raise HTTPException(404, "Không tìm thấy tài khoản nhân viên")
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(admin["id"]),
        actor_username=str(admin["username"]),
        actor_role="admin",
        action="toggle_staff",
        target_type="user",
        target_id=str(updated["id"]),
        target_name=str(updated["username"]),
        details="Mở khóa tài khoản" if request.is_active else "Khóa tài khoản",
    )
    return updated


@app.delete("/api/admin/staff/{user_id}", status_code=204)
def delete_staff(
    user_id: str,
    admin: dict[str, Any] = Depends(require_admin),
) -> None:
    target = rag_service.db.get_user_by_id(user_id)
    if not target or target.get("role") != "staff":
        raise HTTPException(404, "Không tìm thấy tài khoản nhân viên")
    rag_service.db.delete_staff(user_id)
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(admin["id"]),
        actor_username=str(admin["username"]),
        actor_role="admin",
        action="delete_staff",
        target_type="user",
        target_id=user_id,
        target_name=str(target["username"]),
        details=f"Xóa tài khoản nhân viên: {target['display_name']}",
    )


@app.get("/api/admin/activities")
def list_activities(
    limit: int = 100,
    staff_only: bool = False,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    items = rag_service.db.list_activities(
        limit=max(1, min(limit, 500)),
        actor_role="staff" if staff_only else None,
    )
    return {
        "items": items,
        "unread_count": rag_service.db.count_unread_activities(),
    }


@app.post("/api/admin/activities/read-all")
def mark_activities_read(_admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    rag_service.db.mark_all_activities_read()
    return {"unread_count": 0}


@app.get("/api/labels")
def list_labels() -> list[str]:
    return rag_service.db.list_all_labels()


@app.get("/api/manage/members")
def list_members(
    _actor: dict[str, Any] = Depends(require_staff_or_admin),
) -> list[dict[str, Any]]:
    return rag_service.db.list_members()


@app.post("/api/manage/members", status_code=201)
def create_member(
    request: MemberCreateRequest,
    actor: dict[str, Any] = Depends(require_staff_or_admin),
) -> dict[str, Any]:
    if rag_service.db.get_user_by_username(request.username):
        raise HTTPException(409, "Tên đăng nhập đã tồn tại")
    labels = normalize_labels(request.labels, is_document=False)
    member = rag_service.db.create_user(
        user_id=str(uuid4()),
        username=request.username,
        display_name=request.display_name,
        password_hash=hash_password(request.password),
        role="member",
        labels=labels,
    )
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(actor["id"]),
        actor_username=str(actor["username"]),
        actor_role=str(actor["role"]),
        action="create_member",
        target_type="user",
        target_id=str(member["id"]),
        target_name=str(member["username"]),
        details=f"Tạo member '{member['display_name']}' với nhãn: {', '.join(labels) or '(chưa gán)'}",
    )
    return member


@app.patch("/api/manage/members/{user_id}/labels")
def update_member_labels(
    user_id: str,
    request: LabelsUpdateRequest,
    actor: dict[str, Any] = Depends(require_staff_or_admin),
) -> dict[str, Any]:
    target = rag_service.db.get_user_by_id(user_id)
    if not target or target.get("role") != "member":
        raise HTTPException(404, "Không tìm thấy tài khoản nhân viên (member)")
    updated = rag_service.db.update_user_labels(user_id, request.labels)
    if not updated:
        raise HTTPException(404, "Không tìm thấy tài khoản nhân viên (member)")
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(actor["id"]),
        actor_username=str(actor["username"]),
        actor_role=str(actor["role"]),
        action="update_member",
        target_type="user",
        target_id=user_id,
        target_name=str(updated["username"]),
        details=f"Cập nhật nhãn member: {', '.join(updated['labels']) or '(chưa gán)'}",
    )
    return updated


@app.patch("/api/manage/members/{user_id}/status")
def update_member_status(
    user_id: str,
    request: StaffStatusRequest,
    actor: dict[str, Any] = Depends(require_staff_or_admin),
) -> dict[str, Any]:
    target = rag_service.db.get_user_by_id(user_id)
    if not target or target.get("role") != "member":
        raise HTTPException(404, "Không tìm thấy tài khoản nhân viên (member)")
    updated = rag_service.db.update_user_status(
        user_id, request.is_active, allowed_roles=("member",)
    )
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(actor["id"]),
        actor_username=str(actor["username"]),
        actor_role=str(actor["role"]),
        action="toggle_member",
        target_type="user",
        target_id=user_id,
        target_name=str(target["username"]),
        details="Mở khóa tài khoản member" if request.is_active else "Khóa tài khoản member",
    )
    return updated or target


@app.delete("/api/manage/members/{user_id}", status_code=204)
def delete_member(
    user_id: str,
    actor: dict[str, Any] = Depends(require_staff_or_admin),
) -> None:
    target = rag_service.db.get_user_by_id(user_id)
    if not target or target.get("role") != "member":
        raise HTTPException(404, "Không tìm thấy tài khoản nhân viên (member)")
    rag_service.db.delete_user_by_role(user_id, allowed_roles=("member",))
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(actor["id"]),
        actor_username=str(actor["username"]),
        actor_role=str(actor["role"]),
        action="delete_member",
        target_type="user",
        target_id=user_id,
        target_name=str(target["username"]),
        details=f"Xóa tài khoản member: {target['display_name']}",
    )


@app.get("/api/documents")
def list_documents(
    domain: str | None = None,
    user: dict[str, Any] | None = Depends(get_optional_user),
) -> list[dict[str, Any]]:
    docs = rag_service.db.list_documents(domain, include_deleted=False)
    return [doc for doc in docs if rag_service.db.can_access_document(doc, user)]


@app.get("/api/documents/trash")
def list_trash_documents(
    domain: str | None = None,
    _actor: dict[str, Any] = Depends(require_staff_or_admin),
) -> list[dict[str, Any]]:
    return rag_service.db.list_documents(domain, only_deleted=True)


@app.post("/api/documents/upload", status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    domain: str = Form(...),
    access_labels: str = Form(default='["All"]'),
    user: dict[str, Any] = Depends(require_staff_or_admin),
) -> dict[str, Any]:
    if domain not in {"phap_luat", "giao_duc"}:
        raise HTTPException(400, "Domain phải là phap_luat hoặc giao_duc")
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Chỉ chấp nhận tệp PDF")
    content = await file.read()
    if not content:
        raise HTTPException(400, "Tệp PDF rỗng")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Tệp PDF vượt quá giới hạn 50 MB")
    try:
        parsed_labels = json.loads(access_labels) if access_labels.strip() else ["All"]
        if not isinstance(parsed_labels, list):
            parsed_labels = [str(parsed_labels)]
    except Exception:
        parsed_labels = [item.strip() for item in access_labels.split(",") if item.strip()]
    normalized_labels = normalize_labels(parsed_labels, is_document=True)

    document_id, path = document_service.save_upload(
        file.filename, domain, content, access_labels=normalized_labels
    )

    def _index_and_refresh() -> None:
        document_service.index_document(
            document_id, domain, path, access_labels=normalized_labels
        )
        rag_service.invalidate_bm25(domain)

    background_tasks.add_task(_index_and_refresh)
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(user["id"]),
        actor_username=str(user["username"]),
        actor_role=str(user["role"]),
        action="upload",
        target_type="document",
        target_id=document_id,
        target_name=path.name,
        domain=domain,
        details=f"Tải lên PDF ({len(content) / 1024 / 1024:.2f} MB) · Nhãn: {', '.join(normalized_labels)}",
    )
    return {
        "document_id": document_id,
        "filename": path.name,
        "domain": domain,
        "access_labels": normalized_labels,
        "status": "processing",
    }


@app.patch("/api/documents/{document_id}")
def update_document(
    document_id: str,
    request: DocumentUpdateRequest,
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    existing = rag_service.db.get_document_by_id(document_id)
    if not existing:
        raise HTTPException(404, "Không tìm thấy tài liệu")
    safe_name: str | None = None
    if request.filename is not None:
        safe_name = Path(request.filename).name.strip()
        if not safe_name:
            raise HTTPException(400, "Tên tài liệu không hợp lệ")
        if not safe_name.lower().endswith(".pdf"):
            safe_name = f"{safe_name}.pdf"
    updated = rag_service.db.update_document_metadata(
        document_id,
        filename=safe_name,
        access_labels=request.access_labels,
    )
    changes: list[str] = []
    if safe_name and safe_name != existing["filename"]:
        changes.append(f"Đổi tên: '{existing['filename']}' → '{safe_name}'")
    if request.access_labels is not None and updated:
        changes.append(f"Nhãn: {', '.join(updated['access_labels'])}")
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(admin["id"]),
        actor_username=str(admin["username"]),
        actor_role="admin",
        action="update",
        target_type="document",
        target_id=document_id,
        target_name=safe_name or str(existing["filename"]),
        domain=str(existing["domain"]),
        details=" · ".join(changes) or "Cập nhật tài liệu",
    )
    return updated or existing


@app.patch("/api/documents/{document_id}/labels")
def update_document_labels(
    document_id: str,
    request: LabelsUpdateRequest,
    actor: dict[str, Any] = Depends(require_staff_or_admin),
) -> dict[str, Any]:
    existing = rag_service.db.get_document_by_id(document_id)
    if not existing or existing.get("is_deleted"):
        raise HTTPException(404, "Không tìm thấy tài liệu")
    updated = rag_service.db.update_document_metadata(
        document_id, access_labels=request.labels
    )
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(actor["id"]),
        actor_username=str(actor["username"]),
        actor_role=str(actor["role"]),
        action="update",
        target_type="document",
        target_id=document_id,
        target_name=str(existing["filename"]),
        domain=str(existing["domain"]),
        details=f"Cập nhật nhãn tài liệu: {', '.join((updated or existing)['access_labels'])}",
    )
    return updated or existing


@app.put("/api/documents/{document_id}/replace", status_code=202)
async def replace_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, str]:
    existing = rag_service.db.get_document_by_id(document_id)
    if not existing:
        raise HTTPException(404, "Không tìm thấy tài liệu")
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Chỉ chấp nhận tệp PDF")
    content = await file.read()
    if not content:
        raise HTTPException(400, "Tệp PDF rỗng")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Tệp PDF vượt quá giới hạn 50 MB")
    domain = str(existing["domain"])
    safe_name = Path(file.filename).name.strip()
    if not safe_name:
        raise HTTPException(400, "Tên tệp PDF không hợp lệ")
    from app.services.document_service import UPLOAD_ROOT

    path = UPLOAD_ROOT / domain / safe_name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    rag_service.db.update_document_metadata(document_id, filename=safe_name)
    rag_service.db.update_document_status(document_id, "processing", file_path=str(path))

    def _replace_and_refresh() -> None:
        document_service.index_document(document_id, domain, path)
        rag_service.invalidate_bm25(domain)

    background_tasks.add_task(_replace_and_refresh)
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(admin["id"]),
        actor_username=str(admin["username"]),
        actor_role="admin",
        action="update",
        target_type="document",
        target_id=document_id,
        target_name=safe_name,
        domain=domain,
        details=f"Thay thế nội dung tệp PDF ({len(content) / 1024 / 1024:.2f} MB)",
    )
    return {
        "document_id": document_id,
        "filename": safe_name,
        "domain": domain,
        "status": "processing",
    }


@app.delete("/api/documents/{document_id}", status_code=204)
def delete_document(
    document_id: str,
    user: dict[str, Any] = Depends(require_staff_or_admin),
) -> None:
    """Soft-delete document into Trash so it can be restored if deleted by mistake."""
    document = rag_service.db.get_document_by_id(document_id)
    if not document or document.get("is_deleted"):
        raise HTTPException(404, "Không tìm thấy tài liệu")
    rag_service.db.soft_delete_document(document_id, str(user["username"]))
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(user["id"]),
        actor_username=str(user["username"]),
        actor_role=str(user["role"]),
        action="delete",
        target_type="document",
        target_id=document_id,
        target_name=str(document["filename"]),
        domain=str(document["domain"]),
        details="Chuyển tài liệu vào Thùng rác (soft-delete)",
    )


@app.post("/api/documents/{document_id}/restore")
def restore_document(
    document_id: str,
    user: dict[str, Any] = Depends(require_staff_or_admin),
) -> dict[str, Any]:
    document = rag_service.db.get_document_by_id(document_id)
    if not document or not document.get("is_deleted"):
        raise HTTPException(404, "Không tìm thấy tài liệu trong Thùng rác")
    restored = rag_service.db.restore_document(document_id)
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(user["id"]),
        actor_username=str(user["username"]),
        actor_role=str(user["role"]),
        action="restore",
        target_type="document",
        target_id=document_id,
        target_name=str(document["filename"]),
        domain=str(document["domain"]),
        details="Khôi phục tài liệu từ Thùng rác",
    )
    return restored or document


@app.delete("/api/documents/{document_id}/permanent", status_code=204)
def permanent_delete_document(
    document_id: str,
    admin: dict[str, Any] = Depends(require_admin),
) -> None:
    document = rag_service.db.get_document_by_id(document_id)
    if not document:
        raise HTTPException(404, "Không tìm thấy tài liệu")
    try:
        document_service.delete_document(document_id)
    except KeyError as exc:
        raise HTTPException(404, "Không tìm thấy tài liệu") from exc
    rag_service.invalidate_bm25(str(document["domain"]))
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(admin["id"]),
        actor_username=str(admin["username"]),
        actor_role="admin",
        action="permanent_delete",
        target_type="document",
        target_id=document_id,
        target_name=str(document["filename"]),
        domain=str(document["domain"]),
        details="Xóa vĩnh viễn tài liệu (SQLite + Qdrant + BM25)",
    )


def _resolve_media_user(
    header_user: dict[str, Any] | None,
    cookie_token: str | None,
    query_token: str | None,
) -> dict[str, Any] | None:
    if header_user is not None:
        return header_user
    token = cookie_token or query_token
    if not token:
        return None
    try:
        payload = decode_access_token(token)
    except ValueError:
        # Treat stale/invalid cookie gracefully as guest so public ("All") PDFs still load;
        # restricted documents remain strictly blocked by can_access_document() with 403.
        return None
    user = rag_service.db.get_user_by_id(str(payload["sub"]))
    if not user or not user.get("is_active"):
        return None
    return user


@app.get("/api/documents/{document_id}/source")
def document_source(
    document_id: str,
    token: str | None = None,
    vh_rag_token: str | None = Cookie(default=None),
    header_user: dict[str, Any] | None = Depends(get_optional_user),
) -> FileResponse:
    user = _resolve_media_user(header_user, vh_rag_token, token)
    document = rag_service.db.get_document_by_id(document_id)
    if not document:
        raise HTTPException(404, "Không tìm thấy tài liệu")
    if not rag_service.db.can_access_document(document, user):
        raise HTTPException(403, "Bạn không đủ quyền truy cập tài liệu này")
    path = DocumentService.source_path(document)
    if path is None:
        raise HTTPException(404, "Không tìm thấy tệp PDF nguồn")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=str(document["filename"]),
        content_disposition_type="inline",
    )


def _merge_line_rects(rects: list[Any], y_tol: float = 4.0) -> list[Any]:
    """Merge overlapping/adjacent word rectangles on the same line into uniform highlight bars."""
    import pymupdf

    if not rects:
        return []
    sorted_rects = sorted(rects, key=lambda r: (round((r.y0 + r.y1) / 2, 1), r.x0))
    lines: list[list[Any]] = []
    for r in sorted_rects:
        cy = (r.y0 + r.y1) / 2
        if lines and abs(cy - ((lines[-1][0].y0 + lines[-1][0].y1) / 2)) <= y_tol:
            lines[-1].append(r)
        else:
            lines.append([r])
    merged: list[Any] = []
    for line in lines:
        x0 = min(r.x0 for r in line)
        y0 = min(r.y0 for r in line)
        x1 = max(r.x1 for r in line)
        y1 = max(r.y1 for r in line)
        merged.append(pymupdf.Rect(x0, y0, x1, y1))
    return merged


@app.get("/api/documents/{document_id}/highlight")
def document_highlight_page(
    document_id: str,
    page: int = 1,
    q: str = "",
    title: str = "",
    node_id: str = "",
    token: str | None = None,
    vh_rag_token: str | None = Cookie(default=None),
    header_user: dict[str, Any] | None = Depends(get_optional_user),
) -> Response:
    """Render a PDF page as PNG with clean uniform yellow highlight over the cited article/snippet."""
    import re
    import pymupdf

    user = _resolve_media_user(header_user, vh_rag_token, token)

    document = rag_service.db.get_document_by_id(document_id)
    if not document:
        raise HTTPException(404, "Không tìm thấy tài liệu")
    if not rag_service.db.can_access_document(document, user):
        raise HTTPException(403, "Bạn không đủ quyền truy cập tài liệu này")
    path = DocumentService.source_path(document)
    if path is None:
        raise HTTPException(404, "Không tìm thấy tệp PDF nguồn")

    target_title = title.strip()
    node = rag_service.db.get_node_by_id(node_id) if node_id else None
    if node and not target_title:
        target_title = str(node.get("title") or "").strip()
    node_page_start = int(node["page_start"]) if node and node.get("page_start") else None
    node_page_end = int(node["page_end"]) if node and node.get("page_end") else None

    with pymupdf.open(path) as pdf:
        if len(pdf) == 0:
            raise HTTPException(404, "Tệp PDF không có trang nào")
        page_index = max(0, min(page - 1, len(pdf) - 1))
        pdf_page = pdf[page_index]
        raw_rects: list[pymupdf.Rect] = []

        # Strategy 1: Highlight the exact full article block (supports multi-page continuation!)
        art_match = re.search(r"\bĐiều\s+(\d+)\b", target_title, flags=re.IGNORECASE)
        if art_match:
            art_num = art_match.group(1)
            page_lines = pdf_page.get_text("dict").get("blocks", [])
            line_entries: list[tuple[pymupdf.Rect, str]] = []
            for block in page_lines:
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    txt = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
                    if txt:
                        line_entries.append((pymupdf.Rect(line["bbox"]), txt))
            start_re = re.compile(rf"^Điều\s+{re.escape(art_num)}\s*[.:]", flags=re.IGNORECASE)
            next_re = re.compile(r"^Điều\s+\d+\s*[.:]", flags=re.IGNORECASE)
            # If this is a continuation page of a multi-page article, start highlighting from the top of the page
            is_continuation = (
                node_page_start is not None
                and node_page_end is not None
                and node_page_start < page <= node_page_end
            )
            in_article = is_continuation
            for bbox, txt in line_entries:
                # Skip top running headers on continuation pages
                if is_continuation and bbox.y1 < 42 and not next_re.match(txt):
                    continue
                # Stop before footer page numbers
                if re.fullmatch(r"\d{1,4}", txt) and bbox.y0 > pdf_page.rect.height - 60:
                    if in_article:
                        break
                    continue
                if not in_article:
                    if start_re.match(txt):
                        in_article = True
                        raw_rects.append(bbox)
                else:
                    if next_re.match(txt) and not start_re.match(txt):
                        break
                    raw_rects.append(bbox)

        # Strategy 2: Fallback to snippet search (full phrase, no 30-word truncation)
        if not raw_rects:
            clean_query = " ".join(q.split())
            if clean_query:
                found = pdf_page.search_for(clean_query)
                if found:
                    raw_rects.extend(found)
                else:
                    words = clean_query.split()
                    for start in range(0, len(words), 6):
                        frag = " ".join(words[start : start + 8])
                        if len(frag) >= 12:
                            raw_rects.extend(pdf_page.search_for(frag))

        # Merge into one clean bar per line and paint ONE uniform translucent yellow layer (no dark/light stripes!)
        line_rects = _merge_line_rects(raw_rects)
        if line_rects:
            shape = pdf_page.new_shape()
            for rect in line_rects:
                pad = pymupdf.Rect(rect.x0 - 1.5, rect.y0 - 0.8, rect.x1 + 1.5, rect.y1 + 0.8)
                shape.draw_rect(pad)
            shape.finish(color=None, fill=(1.0, 0.92, 0.25), fill_opacity=0.35)
            shape.commit(overlay=True)

        pix = pdf_page.get_pixmap(matrix=pymupdf.Matrix(2.2, 2.2), alpha=False)
        png_bytes = pix.tobytes("png")

    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "no-store"},
    )


def _assert_session_owner(session_id: str, user: dict[str, Any] | None) -> None:
    session = rag_service.db.get_session_by_id(session_id)
    if not session:
        return
    owner_id = session.get("owner_id")
    current_id = str(user["id"]) if user else None
    if owner_id != current_id:
        raise HTTPException(403, "Bạn không có quyền truy cập phiên hội thoại này")


@app.get("/api/sessions")
def list_sessions(
    user: dict[str, Any] | None = Depends(get_optional_user),
) -> list[dict[str, Any]]:
    owner_id = str(user["id"]) if user else None
    return rag_service.db.list_sessions(owner_id=owner_id)


@app.get("/api/sessions/{session_id}/messages")
def list_messages(
    session_id: str,
    user: dict[str, Any] | None = Depends(get_optional_user),
) -> list[dict[str, Any]]:
    _assert_session_owner(session_id, user)
    return rag_service.db.list_messages(session_id)


@app.delete("/api/sessions/{session_id}", status_code=204)
def delete_session(
    session_id: str,
    user: dict[str, Any] | None = Depends(get_optional_user),
) -> None:
    _assert_session_owner(session_id, user)
    rag_service.db.delete_session(session_id)


@app.post("/api/chat/stream")
async def chat_stream(
    request: ChatRequest,
    user: dict[str, Any] | None = Depends(get_optional_user),
) -> StreamingResponse:
    session_id = request.session_id or str(uuid4())
    owner_id = str(user["id"]) if user else None
    if request.session_id:
        _assert_session_owner(session_id, user)
    rag_service.db.upsert_session(
        session_id, request.domain, request.query[:80], owner_id=owner_id
    )
    user_message_id = str(uuid4())
    rag_service.db.add_message(user_message_id, session_id, "user", request.query)

    async def events():
        try:
            result = await asyncio.to_thread(
                rag_service.ask, request.query, request.domain, user=user
            )
            answer = str(result.get("answer", ""))
            citations = list(result.get("citations") or [])
            refused = bool(result.get("refused", False))
            assistant_message_id = str(uuid4())
            rag_service.db.add_message(
                assistant_message_id,
                session_id,
                "assistant",
                answer,
                citations,
                refused,
            )
            yield f"event: meta\ndata: {json.dumps({'session_id': session_id}, ensure_ascii=False)}\n\n"
            for start in range(0, len(answer), 24):
                payload = json.dumps(
                    {"delta": answer[start : start + 24]}, ensure_ascii=False
                )
                yield f"event: token\ndata: {payload}\n\n"
                await asyncio.sleep(0.015)
            done = {
                "message_id": assistant_message_id,
                "citations": citations,
                "refused": refused,
            }
            yield f"event: done\ndata: {json.dumps(done, ensure_ascii=False)}\n\n"
        except Exception as exc:
            payload = json.dumps(
                {"code": "RAG_ERROR", "message": str(exc)}, ensure_ascii=False
            )
            yield f"event: error\ndata: {payload}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
