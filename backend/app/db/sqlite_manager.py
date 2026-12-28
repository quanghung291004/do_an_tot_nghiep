"""SQLite persistence for documents and hierarchical parent nodes."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "backend" / "data" / "vh_rag.db"


def normalize_labels(
    labels: list[str] | tuple[str, ...] | None, *, is_document: bool = False
) -> list[str]:
    """Normalize labels cleanly; for documents, 'All' overrides all other labels."""
    cleaned: list[str] = []
    seen_lower: set[str] = set()
    for raw in labels or []:
        value = " ".join(str(raw).strip().split())
        if not value:
            continue
        low = value.lower()
        if is_document and low == "all":
            return ["All"]
        if low in seen_lower:
            continue
        seen_lower.add(low)
        cleaned.append("All" if low == "all" else value)
    if is_document and not cleaned:
        return ["All"]
    return cleaned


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
                    role TEXT NOT NULL CHECK(role IN ('admin', 'staff', 'member')),
                    is_active INTEGER NOT NULL DEFAULT 1,
                    labels_json TEXT NOT NULL DEFAULT '[]',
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
            if "access_labels_json" not in document_columns:
                connection.execute(
                    """ALTER TABLE documents ADD COLUMN access_labels_json TEXT NOT NULL DEFAULT '["All"]'"""
                )
            if "is_deleted" not in document_columns:
                connection.execute(
                    "ALTER TABLE documents ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0"
                )
            if "deleted_at" not in document_columns:
                connection.execute("ALTER TABLE documents ADD COLUMN deleted_at TIMESTAMP")
            if "deleted_by" not in document_columns:
                connection.execute("ALTER TABLE documents ADD COLUMN deleted_by TEXT")

            session_columns = {
                row[1] for row in connection.execute("PRAGMA table_info(chat_sessions)")
            }
            if "owner_id" not in session_columns:
                connection.execute("ALTER TABLE chat_sessions ADD COLUMN owner_id TEXT")

            # Migrate legacy users table CHECK constraint to include 'member' and labels_json
            users_sql_row = connection.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='users'"
            ).fetchone()
            users_sql = str(users_sql_row[0]) if users_sql_row and users_sql_row[0] else ""
            if "'member'" not in users_sql:
                connection.execute("PRAGMA foreign_keys = OFF")
                try:
                    connection.executescript("""
                        CREATE TABLE users_new (
                            id TEXT PRIMARY KEY,
                            username TEXT NOT NULL UNIQUE,
                            display_name TEXT NOT NULL,
                            password_hash TEXT NOT NULL,
                            role TEXT NOT NULL CHECK(role IN ('admin', 'staff', 'member')),
                            is_active INTEGER NOT NULL DEFAULT 1,
                            labels_json TEXT NOT NULL DEFAULT '[]',
                            created_at TIMESTAMP NOT NULL
                        );
                        INSERT INTO users_new (id, username, display_name, password_hash, role, is_active, labels_json, created_at)
                        SELECT id, username, display_name, password_hash, role, is_active, '[]', created_at FROM users;
                        DROP TABLE users;
                        ALTER TABLE users_new RENAME TO users;
                    """)
                finally:
                    connection.execute("PRAGMA foreign_keys = ON")
            else:
                user_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(users)")
                }
                if "labels_json" not in user_columns:
                    connection.execute(
                        "ALTER TABLE users ADD COLUMN labels_json TEXT NOT NULL DEFAULT '[]'"
                    )

    def upsert_document(
        self,
        document_id: str,
        filename: str,
        domain: str,
        total_pages: int,
        created_at: str | None = None,
        access_labels: list[str] | None = None,
    ) -> None:
        timestamp = created_at or datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            if access_labels is not None:
                normalized = normalize_labels(access_labels, is_document=True)
                connection.execute(
                    """
                    INSERT INTO documents (id, filename, domain, total_pages, created_at, access_labels_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        filename = excluded.filename,
                        domain = excluded.domain,
                        total_pages = excluded.total_pages,
                        access_labels_json = excluded.access_labels_json
                    """,
                    (
                        document_id,
                        filename,
                        domain,
                        total_pages,
                        timestamp,
                        json.dumps(normalized, ensure_ascii=False),
                    ),
                )
            else:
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

    @staticmethod
    def _serialize_document(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if not row:
            return None
        item = dict(row)
        raw_labels = item.pop("access_labels_json", '["All"]')
        try:
            parsed = json.loads(raw_labels) if isinstance(raw_labels, str) else list(raw_labels)
        except Exception:
            parsed = ["All"]
        item["access_labels"] = normalize_labels(parsed, is_document=True)
        item["is_deleted"] = bool(item.get("is_deleted", 0))
        return item

    @staticmethod
    def _serialize_user(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if not row:
            return None
        item = dict(row)
        raw_labels = item.pop("labels_json", "[]")
        try:
            parsed = json.loads(raw_labels) if isinstance(raw_labels, str) else list(raw_labels)
        except Exception:
            parsed = []
        item["labels"] = normalize_labels(parsed, is_document=False)
        item["is_active"] = bool(item.get("is_active", 1))
        return item

    def get_document_by_id(self, document_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?",
                (document_id,),
            ).fetchone()
        return self._serialize_document(row)

    def list_documents(
        self,
        domain: str | None = None,
        *,
        include_deleted: bool = False,
        only_deleted: bool = False,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if domain:
            clauses.append("domain = ?")
            params.append(domain)
        if only_deleted:
            clauses.append("is_deleted = 1")
        elif not include_deleted:
            clauses.append("is_deleted = 0")
        query = "SELECT * FROM documents"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC"
        with self._connect() as connection:
            rows = connection.execute(query, tuple(params)).fetchall()
        return [self._serialize_document(row) for row in rows if row]  # type: ignore[misc]

    @staticmethod
    def can_access_document(
        document: dict[str, Any], user: dict[str, Any] | None = None
    ) -> bool:
        if document.get("is_deleted"):
            return False
        role = str(user.get("role")) if user else "guest"
        if role in {"admin", "staff"}:
            return True
        doc_labels = {
            label.lower() for label in normalize_labels(document.get("access_labels"), is_document=True)
        }
        if "all" in doc_labels:
            return True
        if role != "member" or not user:
            return False
        user_labels = {
            label.lower() for label in normalize_labels(user.get("labels"), is_document=False)
        }
        return bool(doc_labels & user_labels)

    def get_accessible_document_ids(
        self, domain: str | None = None, user: dict[str, Any] | None = None
    ) -> set[str]:
        docs = self.list_documents(domain=domain, include_deleted=False)
        return {
            str(doc["id"]) for doc in docs if self.can_access_document(doc, user)
        }

    def soft_delete_document(self, document_id: str, deleted_by: str) -> dict[str, Any] | None:
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                "UPDATE documents SET is_deleted = 1, deleted_at = ?, deleted_by = ? WHERE id = ?",
                (timestamp, deleted_by, document_id),
            )
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        return self._serialize_document(row)

    def restore_document(self, document_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE documents SET is_deleted = 0, deleted_at = NULL, deleted_by = NULL WHERE id = ?",
                (document_id,),
            )
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        return self._serialize_document(row)

    def list_all_labels(self) -> list[str]:
        labels: set[str] = set()
        for doc in self.list_documents(include_deleted=False):
            for label in doc.get("access_labels", []):
                if label.lower() != "all":
                    labels.add(label)
        with self._connect() as connection:
            rows = connection.execute("SELECT labels_json FROM users").fetchall()
        for row in rows:
            try:
                for label in json.loads(row[0] or "[]"):
                    if str(label).strip() and str(label).strip().lower() != "all":
                        labels.add(str(label).strip())
            except Exception:
                continue
        return ["All", *sorted(labels, key=str.lower)]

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

    def delete_document_nodes(self, document_id: str) -> None:
        """Delete only parsed parent nodes for a document, preserving metadata & ACL labels."""
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM document_nodes WHERE document_id = ?", (document_id,)
            )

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
        self,
        session_id: str,
        domain: str,
        title: str,
        *,
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO chat_sessions (id, domain, title, owner_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (session_id, domain, title, owner_id, timestamp, timestamp),
            )
            row = connection.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone()
        return dict(row)

    def get_session_by_id(self, session_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone()
        return dict(row) if row else None

    def list_sessions(
        self, limit: int = 30, *, owner_id: str | None = None
    ) -> list[dict[str, Any]]:
        with self._connect() as connection:
            if owner_id is None:
                rows = connection.execute(
                    "SELECT * FROM chat_sessions WHERE owner_id IS NULL ORDER BY updated_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM chat_sessions WHERE owner_id = ? ORDER BY updated_at DESC LIMIT ?",
                    (owner_id, limit),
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
        access_labels: list[str] | None = None,
    ) -> dict[str, Any] | None:
        with self._connect() as connection:
            if filename is not None:
                connection.execute(
                    "UPDATE documents SET filename = ? WHERE id = ?",
                    (filename, document_id),
                )
            if access_labels is not None:
                normalized = normalize_labels(access_labels, is_document=True)
                connection.execute(
                    "UPDATE documents SET access_labels_json = ? WHERE id = ?",
                    (json.dumps(normalized, ensure_ascii=False), document_id),
                )
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        return self._serialize_document(row)

    # --- Users & RBAC ---

    def create_user(
        self,
        user_id: str,
        username: str,
        display_name: str,
        password_hash: str,
        role: str = "staff",
        labels: list[str] | None = None,
    ) -> dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat()
        normalized = normalize_labels(labels, is_document=False)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO users (id, username, display_name, password_hash, role, is_active, labels_json, created_at)
                VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    user_id,
                    username.strip().lower(),
                    display_name.strip(),
                    password_hash,
                    role,
                    json.dumps(normalized, ensure_ascii=False),
                    timestamp,
                ),
            )
            row = connection.execute(
                "SELECT id, username, display_name, role, is_active, labels_json, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return self._serialize_user(row)  # type: ignore[return-value]

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?",
                (username.strip().lower(),),
            ).fetchone()
        return self._serialize_user(row)

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, username, display_name, role, is_active, labels_json, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return self._serialize_user(row)

    def has_admin(self) -> bool:
        with self._connect() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM users WHERE role = 'admin'"
            ).fetchone()[0]
        return int(count) > 0

    def list_users_by_role(self, role: str) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, username, display_name, role, is_active, labels_json, created_at
                FROM users
                WHERE role = ?
                ORDER BY created_at DESC
                """,
                (role,),
            ).fetchall()
        return [self._serialize_user(row) for row in rows if row]  # type: ignore[misc]

    def list_staff(self) -> list[dict[str, Any]]:
        return self.list_users_by_role("staff")

    def list_members(self) -> list[dict[str, Any]]:
        return self.list_users_by_role("member")

    def update_user_labels(self, user_id: str, labels: list[str]) -> dict[str, Any] | None:
        normalized = normalize_labels(labels, is_document=False)
        with self._connect() as connection:
            connection.execute(
                "UPDATE users SET labels_json = ? WHERE id = ? AND role = 'member'",
                (json.dumps(normalized, ensure_ascii=False), user_id),
            )
            row = connection.execute(
                "SELECT id, username, display_name, role, is_active, labels_json, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return self._serialize_user(row)

    def update_user_status(
        self, user_id: str, is_active: bool, *, allowed_roles: tuple[str, ...] = ("staff",)
    ) -> dict[str, Any] | None:
        placeholders = ",".join("?" for _ in allowed_roles)
        with self._connect() as connection:
            connection.execute(
                f"UPDATE users SET is_active = ? WHERE id = ? AND role IN ({placeholders})",
                (int(is_active), user_id, *allowed_roles),
            )
            row = connection.execute(
                "SELECT id, username, display_name, role, is_active, labels_json, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return self._serialize_user(row)

    def delete_user_by_role(
        self, user_id: str, *, allowed_roles: tuple[str, ...] = ("staff",)
    ) -> bool:
        placeholders = ",".join("?" for _ in allowed_roles)
        with self._connect() as connection:
            cursor = connection.execute(
                f"DELETE FROM users WHERE id = ? AND role IN ({placeholders})",
                (user_id, *allowed_roles),
            )
        return cursor.rowcount > 0

    def delete_staff(self, user_id: str) -> bool:
        return self.delete_user_by_role(user_id, allowed_roles=("staff",))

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
