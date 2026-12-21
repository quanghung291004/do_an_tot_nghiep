"""SQLite persistence for documents and hierarchical parent nodes."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "backend" / "data" / "vh_rag.db"


class SQLiteManager:
    """Small, dependency-free repository for VH-RAG metadata and parent contexts."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def init_db(self) -> None:
        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    total_pages INTEGER NOT NULL,
                    created_at TIMESTAMP NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    domain TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    citations_json TEXT NOT NULL DEFAULT '[]',
                    refused INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS document_nodes (
                    node_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    chapter TEXT,
                    title TEXT NOT NULL,
                    full_text TEXT NOT NULL,
                    page_start INTEGER NOT NULL,
                    page_end INTEGER NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_document_nodes_document_id
                    ON document_nodes(document_id);
                CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id
                    ON chat_messages(session_id, created_at);

                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin', 'staff')),
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TIMESTAMP NOT NULL
                );

                CREATE TABLE IF NOT EXISTS activity_logs (
                    id TEXT PRIMARY KEY,
                    actor_id TEXT,
                    actor_username TEXT NOT NULL,
                    actor_role TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target_type TEXT NOT NULL,
                    target_id TEXT,
                    target_name TEXT NOT NULL,
                    domain TEXT,
                    details TEXT,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP NOT NULL,
                    FOREIGN KEY (actor_id) REFERENCES users(id) ON DELETE SET NULL
                );

                CREATE INDEX IF NOT EXISTS idx_activity_logs_created_at
                    ON activity_logs(created_at DESC);
                """)
            document_columns = {
                row[1] for row in connection.execute("PRAGMA table_info(documents)")
            }
            if "status" not in document_columns:
                connection.execute(
                    "ALTER TABLE documents ADD COLUMN status TEXT NOT NULL DEFAULT 'ready'"
                )
            if "file_path" not in document_columns:
                connection.execute("ALTER TABLE documents ADD COLUMN file_path TEXT")

    def upsert_document(
        self,
        document_id: str,
        filename: str,
        domain: str,
        total_pages: int,
        created_at: str | None = None,
    ) -> None:
        timestamp = created_at or datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO documents (id, filename, domain, total_pages, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    filename = excluded.filename,
                    domain = excluded.domain,
                    total_pages = excluded.total_pages
                """,
                (document_id, filename, domain, total_pages, timestamp),
            )

    def upsert_nodes(self, nodes: list[dict[str, Any]]) -> None:
        if not nodes:
            return
        with self._connect() as connection:
            connection.executemany(
                """
                INSERT INTO document_nodes (
                    node_id, document_id, chapter, title, full_text, page_start, page_end
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(node_id) DO UPDATE SET
                    document_id = excluded.document_id,
                    chapter = excluded.chapter,
                    title = excluded.title,
                    full_text = excluded.full_text,
                    page_start = excluded.page_start,
                    page_end = excluded.page_end
                """,
                [
                    (
                        node["node_id"],
                        node["document_id"],
                        node.get("chapter"),
                        node["title"],
                        node["full_text"],
                        node["page_start"],
                        node["page_end"],
                    )
                    for node in nodes
                ],
            )

    def get_node_by_id(self, node_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM document_nodes WHERE node_id = ?",
                (node_id,),
            ).fetchone()
        return dict(row) if row else None

    def get_document_by_id(self, document_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?",
                (document_id,),
            ).fetchone()
        return dict(row) if row else None

    def list_documents(self, domain: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM documents"
        params: tuple[str, ...] = ()
        if domain:
            query += " WHERE domain = ?"
            params = (domain,)
        query += " ORDER BY created_at DESC"
        with self._connect() as connection:
            return [dict(row) for row in connection.execute(query, params).fetchall()]

    def update_document_status(
        self, document_id: str, status: str, *, file_path: str | None = None
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE documents SET status = ?, file_path = COALESCE(?, file_path) WHERE id = ?",
                (status, file_path, document_id),
            )

    def get_nodes_by_document(self, document_id: str) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM document_nodes WHERE document_id = ? ORDER BY page_start",
                (document_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_document(self, document_id: str) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))

    def count_nodes(self, document_id: str | None = None) -> int:
        query = "SELECT COUNT(*) FROM document_nodes"
        params: tuple[str, ...] = ()
        if document_id:
            query += " WHERE document_id = ?"
            params = (document_id,)
        with self._connect() as connection:
            return int(connection.execute(query, params).fetchone()[0])

    def upsert_session(
        self, session_id: str, domain: str, title: str
    ) -> dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO chat_sessions (id, domain, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (session_id, domain, title, timestamp, timestamp),
            )
            row = connection.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone()
        return dict(row)

    def list_sessions(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM chat_sessions ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def add_message(
        self,
        message_id: str,
        session_id: str,
        role: str,
        content: str,
        citations: list[dict[str, Any]] | None = None,
        refused: bool = False,
    ) -> None:
        import json

        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO chat_messages (
                    id, session_id, role, content, citations_json, refused, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    session_id,
                    role,
                    content,
                    json.dumps(citations or [], ensure_ascii=False),
                    int(refused),
                    timestamp,
                ),
            )
            connection.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                (timestamp, session_id),
            )

    def list_messages(self, session_id: str) -> list[dict[str, Any]]:
        import json

        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY created_at",
                (session_id,),
            ).fetchall()
        messages: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["citations"] = json.loads(item.pop("citations_json"))
            item["refused"] = bool(item["refused"])
            messages.append(item)
        return messages

    def delete_session(self, session_id: str) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))

    def update_document_metadata(
        self,
        document_id: str,
        *,
        filename: str | None = None,
    ) -> dict[str, Any] | None:
        with self._connect() as connection:
            if filename is not None:
                connection.execute(
                    "UPDATE documents SET filename = ? WHERE id = ?",
                    (filename, document_id),
                )
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        return dict(row) if row else None

    # --- Users & RBAC ---

    def create_user(
        self,
        user_id: str,
        username: str,
        display_name: str,
        password_hash: str,
        role: str = "staff",
    ) -> dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO users (id, username, display_name, password_hash, role, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, 1, ?)
                """,
                (user_id, username.strip().lower(), display_name.strip(), password_hash, role, timestamp),
            )
            row = connection.execute(
                "SELECT id, username, display_name, role, is_active, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return {**dict(row), "is_active": bool(row["is_active"])}

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?",
                (username.strip().lower(),),
            ).fetchone()
        if not row:
            return None
        return {**dict(row), "is_active": bool(row["is_active"])}

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, username, display_name, role, is_active, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if not row:
            return None
        return {**dict(row), "is_active": bool(row["is_active"])}

    def has_admin(self) -> bool:
        with self._connect() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM users WHERE role = 'admin'"
            ).fetchone()[0]
        return int(count) > 0

    def list_staff(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, username, display_name, role, is_active, created_at
                FROM users
                WHERE role = 'staff'
                ORDER BY created_at DESC
                """
            ).fetchall()
        return [{**dict(row), "is_active": bool(row["is_active"])} for row in rows]

    def update_user_status(self, user_id: str, is_active: bool) -> dict[str, Any] | None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE users SET is_active = ? WHERE id = ? AND role = 'staff'",
                (int(is_active), user_id),
            )
            row = connection.execute(
                "SELECT id, username, display_name, role, is_active, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if not row:
            return None
        return {**dict(row), "is_active": bool(row["is_active"])}

    def delete_staff(self, user_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM users WHERE id = ? AND role = 'staff'",
                (user_id,),
            )
        return cursor.rowcount > 0

    # --- Activity Logs ---

    def add_activity(
        self,
        activity_id: str,
        *,
        actor_id: str | None,
        actor_username: str,
        actor_role: str,
        action: str,
        target_type: str,
        target_id: str | None,
        target_name: str,
        domain: str | None = None,
        details: str | None = None,
    ) -> dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO activity_logs (
                    id, actor_id, actor_username, actor_role, action,
                    target_type, target_id, target_name, domain, details,
                    is_read, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    activity_id,
                    actor_id,
                    actor_username,
                    actor_role,
                    action,
                    target_type,
                    target_id,
                    target_name,
                    domain,
                    details,
                    timestamp,
                ),
            )
            row = connection.execute(
                "SELECT * FROM activity_logs WHERE id = ?", (activity_id,)
            ).fetchone()
        return {**dict(row), "is_read": bool(row["is_read"])}

    def list_activities(
        self,
        *,
        limit: int = 100,
        actor_role: str | None = None,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM activity_logs"
        params: list[Any] = []
        if actor_role:
            query += " WHERE actor_role = ?"
            params.append(actor_role)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as connection:
            rows = connection.execute(query, tuple(params)).fetchall()
        return [{**dict(row), "is_read": bool(row["is_read"])} for row in rows]

    def count_unread_activities(self) -> int:
        with self._connect() as connection:
            return int(
                connection.execute(
                    "SELECT COUNT(*) FROM activity_logs WHERE is_read = 0 AND actor_role = 'staff'"
                ).fetchone()[0]
            )

    def mark_all_activities_read(self) -> None:
        with self._connect() as connection:
            connection.execute("UPDATE activity_logs SET is_read = 1 WHERE is_read = 0")
