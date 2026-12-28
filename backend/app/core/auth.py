"""Lightweight RBAC authentication utilities using Python stdlib only."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import Depends, Header, HTTPException

DEFAULT_TOKEN_TTL_SECONDS = 60 * 60 * 12  # 12 hours
_DEV_FALLBACK_SECRET = secrets.token_hex(32)


def _secret_key() -> bytes:
    configured = os.getenv("AUTH_SECRET_KEY", "").strip()
    if configured:
        return configured.encode("utf-8")
    return _DEV_FALLBACK_SECRET.encode("utf-8")


def hash_password(password: str) -> str:
    """Hash a password using scrypt with a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${base64.b64encode(salt).decode()}${base64.b64encode(derived).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored scrypt hash in constant time."""
    try:
        scheme, salt_b64, hash_b64 = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64.encode())
        expected = base64.b64decode(hash_b64.encode())
    except Exception:
        return False
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=len(expected),
    )
    return hmac.compare_digest(derived, expected)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def create_access_token(
    user: dict[str, Any], ttl_seconds: int = DEFAULT_TOKEN_TTL_SECONDS
) -> str:
    """Create a signed stateless bearer token containing user id, username, and role."""
    payload = {
        "sub": str(user["id"]),
        "username": str(user["username"]),
        "role": str(user["role"]),
        "exp": int(time.time()) + ttl_seconds,
    }
    encoded = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    sig = hmac.new(_secret_key(), encoded.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify signature and expiration of a signed bearer token."""
    try:
        encoded, sig_b64 = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Token không hợp lệ") from exc
    expected_sig = hmac.new(
        _secret_key(), encoded.encode("ascii"), hashlib.sha256
    ).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise ValueError("Chữ ký token không hợp lệ") from exc
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Chữ ký token không khớp")
    payload = json.loads(_b64url_decode(encoded).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Phiên đăng nhập đã hết hạn")
    return payload


def extract_bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Vui lòng đăng nhập để thực hiện thao tác này")
    return authorization[7:].strip()


def make_auth_dependencies(get_db):
    """Build FastAPI dependencies bound to the active SQLiteManager instance."""

    def get_current_user(
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        token = extract_bearer_token(authorization)
        try:
            payload = decode_access_token(token)
        except ValueError as exc:
            raise HTTPException(401, str(exc)) from exc
        user = get_db().get_user_by_id(str(payload["sub"]))
        if not user or not user.get("is_active"):
            raise HTTPException(401, "Tài khoản không tồn tại hoặc đã bị khóa")
        return user

    def get_optional_user(
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any] | None:
        if not authorization or not authorization.lower().startswith("bearer "):
            return None
        token = authorization[7:].strip()
        try:
            payload = decode_access_token(token)
        except ValueError:
            return None
        user = get_db().get_user_by_id(str(payload["sub"]))
        if not user or not user.get("is_active"):
            return None
        return user

    def require_admin(
        user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if user.get("role") != "admin":
            raise HTTPException(403, "Chức năng này chỉ dành cho tài khoản Admin")
        return user

    def require_staff_or_admin(
        user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if user.get("role") not in {"admin", "staff"}:
            raise HTTPException(403, "Chức năng này chỉ dành cho Staff hoặc Admin")
        return user

    return get_current_user, get_optional_user, require_admin, require_staff_or_admin
