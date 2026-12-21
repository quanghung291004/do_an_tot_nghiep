from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.db.sqlite_manager import SQLiteManager  # noqa: E402
from app.main import app, document_service, rag_service  # noqa: E402


class Phase4ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = SQLiteManager(Path(self.temp.name) / "phase4.db")
        self.db_patch = patch.object(rag_service, "db", self.db)
        self.document_db_patch = patch.object(document_service, "db", self.db)
        self.db_patch.start()
        self.document_db_patch.start()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        self.document_db_patch.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    def test_health_documents_and_sessions(self) -> None:
        self.db.upsert_document("doc-1", "sample.pdf", "phap_luat", 10)

        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertEqual(self.client.get("/api/documents").json()[0]["id"], "doc-1")
        self.assertEqual(self.client.get("/api/sessions").json(), [])

    def test_chat_stream_persists_session_and_messages(self) -> None:
        result = {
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
        }
        with patch.object(rag_service, "ask", return_value=result):
            response = self.client.post(
                "/api/chat/stream",
                json={"domain": "phap_luat", "query": "Điều 1 quy định gì?"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("event: meta", response.text)
        self.assertIn("event: token", response.text)
        self.assertIn("event: done", response.text)
        sessions = self.db.list_sessions()
        self.assertEqual(len(sessions), 1)
        messages = self.db.list_messages(str(sessions[0]["id"]))
        self.assertEqual(
            [message["role"] for message in messages], ["user", "assistant"]
        )
        self.assertEqual(messages[1]["citations"][0]["page_start"], 2)


if __name__ == "__main__":
    unittest.main()
