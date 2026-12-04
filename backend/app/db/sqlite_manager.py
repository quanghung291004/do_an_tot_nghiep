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
                """)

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
