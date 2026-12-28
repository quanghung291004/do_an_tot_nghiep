from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Domain = Literal["phap_luat", "giao_duc"]


class ChatRequest(BaseModel):
    session_id: str | None = None
    domain: Domain
    query: str = Field(min_length=1, max_length=4000)


class Citation(BaseModel):
    document_id: str | None = None
    filename: str | None = None
    node_id: str | None = None
    title: str | None = None
    page_start: int | None = None
    page_end: int | None = None
    snippet: str | None = None


class SessionSummary(BaseModel):
    id: str
    domain: Domain
    title: str
    created_at: str
    updated_at: str


class ChatMessage(BaseModel):
    id: str
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    citations: list[Citation] = []
    refused: bool = False
    created_at: str


class DocumentSummary(BaseModel):
    id: str
    filename: str
    domain: Domain
    total_pages: int
    created_at: str
    status: str = "ready"


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    domain: Domain
    status: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    qdrant: bool
    database: bool
    timestamp: datetime


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserSummary(BaseModel):
    id: str
    username: str
    display_name: str
    role: Literal["admin", "staff", "member"]
    is_active: bool
    labels: list[str] = []
    created_at: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class StaffCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6, max_length=128)


class StaffStatusRequest(BaseModel):
    is_active: bool


class DocumentUpdateRequest(BaseModel):
    filename: str | None = Field(default=None, min_length=1, max_length=255)
    access_labels: list[str] | None = None


class MemberCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6, max_length=128)
    labels: list[str] = []


class LabelsUpdateRequest(BaseModel):
    labels: list[str] = []


class ActivityLog(BaseModel):
    id: str
    actor_id: str | None = None
    actor_username: str
    actor_role: str
    action: str
    target_type: str
    target_id: str | None = None
    target_name: str
    domain: str | None = None
    details: str | None = None
    is_read: bool
    created_at: str
