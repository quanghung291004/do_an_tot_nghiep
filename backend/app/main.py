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
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

BACKEND_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_ROOT / ".env")

from app.core.auth import (  # noqa: E402
    create_access_token,
    hash_password,
    make_auth_dependencies,
    verify_password,
)
from app.schemas.api import (  # noqa: E402
    ChatRequest,
    DocumentUpdateRequest,
    HealthResponse,
    LoginRequest,
    StaffCreateRequest,
    StaffStatusRequest,
)
from app.services.document_service import DocumentService  # noqa: E402
from app.services.rag_service import RAGService  # noqa: E402

rag_service = RAGService()
document_service = DocumentService(rag_service.client, rag_service.db)
get_current_user, require_admin = make_auth_dependencies(lambda: rag_service.db)


def ensure_default_admin() -> None:
    if rag_service.db.has_admin():
        return
    username = os.getenv("ADMIN_USERNAME", "admin").strip().lower() or "admin"
    password = os.getenv("ADMIN_PASSWORD", "Admin@123456")
    display_name = os.getenv("ADMIN_DISPLAY_NAME", "Quản trị viên").strip() or "Quản trị viên"
    if not rag_service.db.get_user_by_username(username):
        rag_service.db.create_user(
            user_id=str(uuid4()),
            username=username,
            display_name=display_name,
            password_hash=hash_password(password),
            role="admin",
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
def login(request: LoginRequest) -> dict[str, Any]:
    ensure_default_admin()
    user = rag_service.db.get_user_by_username(request.username)
    if not user or not verify_password(request.password, str(user["password_hash"])):
        raise HTTPException(401, "Sai tên đăng nhập hoặc mật khẩu")
    if not user.get("is_active"):
        raise HTTPException(403, "Tài khoản đã bị khóa. Vui lòng liên hệ Admin.")
    safe_user = {k: v for k, v in user.items() if k != "password_hash"}
    return {
        "access_token": create_access_token(safe_user),
        "token_type": "bearer",
        "user": safe_user,
    }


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


@app.get("/api/documents")
def list_documents(domain: str | None = None) -> list[dict[str, Any]]:
    return rag_service.db.list_documents(domain)


@app.post("/api/documents/upload", status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    domain: str = Form(...),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    if domain not in {"phap_luat", "giao_duc"}:
        raise HTTPException(400, "Domain phải là phap_luat hoặc giao_duc")
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Chỉ chấp nhận tệp PDF")
    content = await file.read()
    if not content:
        raise HTTPException(400, "Tệp PDF rỗng")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Tệp PDF vượt quá giới hạn 50 MB")
    document_id, path = document_service.save_upload(file.filename, domain, content)

    def _index_and_refresh() -> None:
        document_service.index_document(document_id, domain, path)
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
        details=f"Tải lên tài liệu PDF ({len(content) / 1024 / 1024:.2f} MB)",
    )
    return {
        "document_id": document_id,
        "filename": path.name,
        "domain": domain,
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
    safe_name = Path(request.filename).name.strip()
    if not safe_name:
        raise HTTPException(400, "Tên tài liệu không hợp lệ")
    if not safe_name.lower().endswith(".pdf"):
        safe_name = f"{safe_name}.pdf"
    updated = rag_service.db.update_document_metadata(document_id, filename=safe_name)
    rag_service.db.add_activity(
        str(uuid4()),
        actor_id=str(admin["id"]),
        actor_username=str(admin["username"]),
        actor_role="admin",
        action="update",
        target_type="document",
        target_id=document_id,
        target_name=safe_name,
        domain=str(existing["domain"]),
        details=f"Đổi tên hiển thị từ '{existing['filename']}' sang '{safe_name}'",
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
    user: dict[str, Any] = Depends(get_current_user),
) -> None:
    document = rag_service.db.get_document_by_id(document_id)
    try:
        document_service.delete_document(document_id)
    except KeyError as exc:
        raise HTTPException(404, "Không tìm thấy tài liệu") from exc
    if document:
        rag_service.invalidate_bm25(str(document["domain"]))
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
            details="Xóa tài liệu khỏi kho tri thức (SQLite + Qdrant + BM25)",
        )


@app.get("/api/documents/{document_id}/source")
def document_source(document_id: str) -> FileResponse:
    document = rag_service.db.get_document_by_id(document_id)
    if not document:
        raise HTTPException(404, "Không tìm thấy tài liệu")
    path = DocumentService.source_path(document)
    if path is None:
        raise HTTPException(404, "Không tìm thấy tệp PDF nguồn")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=str(document["filename"]),
        content_disposition_type="inline",
    )


@app.get("/api/sessions")
def list_sessions() -> list[dict[str, Any]]:
    return rag_service.db.list_sessions()


@app.get("/api/sessions/{session_id}/messages")
def list_messages(session_id: str) -> list[dict[str, Any]]:
    return rag_service.db.list_messages(session_id)


@app.delete("/api/sessions/{session_id}", status_code=204)
def delete_session(session_id: str) -> None:
    rag_service.db.delete_session(session_id)


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest) -> StreamingResponse:
    session_id = request.session_id or str(uuid4())
    rag_service.db.upsert_session(session_id, request.domain, request.query[:80])
    user_message_id = str(uuid4())
    rag_service.db.add_message(user_message_id, session_id, "user", request.query)

    async def events():
        try:
            result = await asyncio.to_thread(
                rag_service.ask, request.query, request.domain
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
