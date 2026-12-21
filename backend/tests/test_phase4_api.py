from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.db.sqlite_manager import SQLiteManager  # noqa: E402
from app.main import app, document_service, rag_service  # noqa: E402


def configure_test_database(monkeypatch, tmp_path: Path) -> SQLiteManager:
    db = SQLiteManager(tmp_path / "phase4.db")
    monkeypatch.setattr(rag_service, "db", db)
    monkeypatch.setattr(document_service, "db", db)
    monkeypatch.setattr(document_service, "client", rag_service.client)
    return db


def test_health_documents_and_sessions(monkeypatch, tmp_path: Path) -> None:
    db = configure_test_database(monkeypatch, tmp_path)
    db.upsert_document("doc-1", "sample.pdf", "phap_luat", 10)
    client = TestClient(app)

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/documents").json()[0]["id"] == "doc-1"
    assert client.get("/api/sessions").json() == []


def test_chat_stream_persists_session_and_messages(monkeypatch, tmp_path: Path) -> None:
    db = configure_test_database(monkeypatch, tmp_path)
    monkeypatch.setattr(
        rag_service,
        "ask",
        lambda query, domain: {
            "answer": "Câu trả lời dựa trên nguồn tài liệu.",
            "citations": [
                {
                    "document_id": "doc-1",
                    "filename": "sample.pdf",
                    "node_id": "doc-1:dieu_1",
                    "title": "Điều 1",
                    "page_start": 2,
                    "page_end": 2,
                }
            ],
            "refused": False,
        },
    )
    client = TestClient(app)

    response = client.post(
        "/api/chat/stream",
        json={"domain": "phap_luat", "query": "Điều 1 quy định gì?"},
    )

    assert response.status_code == 200
    assert "event: meta" in response.text
    assert "event: token" in response.text
    assert "event: done" in response.text
    sessions = db.list_sessions()
    assert len(sessions) == 1
    messages = db.list_messages(str(sessions[0]["id"]))
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert messages[1]["citations"][0]["page_start"] == 2
