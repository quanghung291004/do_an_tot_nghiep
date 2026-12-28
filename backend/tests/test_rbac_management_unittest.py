from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.db.sqlite_manager import SQLiteManager, normalize_labels  # noqa: E402
from app.generation.generator import PERMISSION_DENIED_ANSWER  # noqa: E402
from app.generation.pipeline import RAGPipeline  # noqa: E402
from app.main import app, document_service, ensure_default_admin, rag_service  # noqa: E402


class RBACManagementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = SQLiteManager(Path(self.temp.name) / "rbac_test.db")
        self.db_patch = patch.object(rag_service, "db", self.db)
        self.document_db_patch = patch.object(document_service, "db", self.db)
        self.db_patch.start()
        self.document_db_patch.start()
        ensure_default_admin()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        self.document_db_patch.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    def _login(self, username: str, password: str) -> dict:
        response = self.client.post(
            "/api/auth/login", json={"username": username, "password": password}
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_label_all_override_rule(self) -> None:
        self.assertEqual(
            normalize_labels(["HR", "All", "Finance"], is_document=True),
            ["All"],
        )
        self.assertEqual(
            normalize_labels(["hr", "all", "HR"], is_document=True),
            ["All"],
        )
        self.assertEqual(normalize_labels([], is_document=True), ["All"])
        self.assertEqual(
            normalize_labels(["HR", "KeToan", "hr"], is_document=False),
            ["HR", "KeToan"],
        )

    def test_unauthenticated_blocked(self) -> None:
        self.assertEqual(self.client.get("/api/admin/staff").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/activities").status_code, 401)
        self.assertEqual(self.client.get("/api/manage/members").status_code, 401)
        self.assertEqual(self.client.delete("/api/documents/missing").status_code, 401)
        self.assertEqual(
            self.client.patch("/api/documents/missing", json={"filename": "a.pdf"}).status_code,
            401,
        )

    def test_member_labels_soft_delete_and_pipeline_guard(self) -> None:
        admin_auth = self._login("admin", "Admin@123456")
        admin_headers = {"Authorization": f"Bearer {admin_auth['access_token']}"}

        # Admin creates staff
        staff_res = self.client.post(
            "/api/admin/staff",
            headers=admin_headers,
            json={"username": "staff01", "display_name": "Staff 1", "password": "password123"},
        )
        self.assertEqual(staff_res.status_code, 201, staff_res.text)
        staff_headers = {
            "Authorization": f"Bearer {self._login('staff01', 'password123')['access_token']}"
        }

        # Staff creates two members with different labels
        m_hr = self.client.post(
            "/api/manage/members",
            headers=staff_headers,
            json={
                "username": "nv_hr",
                "display_name": "NV HR",
                "password": "password123",
                "labels": ["HR", "PhapChe"],
            },
        )
        self.assertEqual(m_hr.status_code, 201, m_hr.text)
        hr_headers = {
            "Authorization": f"Bearer {self._login('nv_hr', 'password123')['access_token']}"
        }

        m_sales = self.client.post(
            "/api/manage/members",
            headers=staff_headers,
            json={
                "username": "nv_sales",
                "display_name": "NV Sales",
                "password": "password123",
                "labels": ["Sales"],
            },
        )
        self.assertEqual(m_sales.status_code, 201, m_sales.text)
        sales_headers = {
            "Authorization": f"Bearer {self._login('nv_sales', 'password123')['access_token']}"
        }

        # Seed public + restricted docs
        self.db.upsert_document("doc_public", "public.pdf", "phap_luat", 3)
        self.db.update_document_metadata("doc_public", access_labels=["HR", "All"])  # overrides to ["All"]
        self.db.upsert_document("doc_hr", "hr_internal.pdf", "phap_luat", 5)
        self.db.update_document_metadata("doc_hr", access_labels=["HR"])

        # Guest & Sales see only public; HR sees both
        self.assertEqual([d["id"] for d in self.client.get("/api/documents").json()], ["doc_public"])
        self.assertEqual(
            [d["id"] for d in self.client.get("/api/documents", headers=sales_headers).json()],
            ["doc_public"],
        )
        self.assertEqual(
            {d["id"] for d in self.client.get("/api/documents", headers=hr_headers).json()},
            {"doc_public", "doc_hr"},
        )

        # Sales blocked from reading HR doc source (403)
        self.assertEqual(
            self.client.get("/api/documents/doc_hr/source", headers=sales_headers).status_code,
            403,
        )

        # Member cannot manage documents or members
        self.assertEqual(
            self.client.delete("/api/documents/doc_public", headers=hr_headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/manage/members", headers=hr_headers).status_code,
            403,
        )

        # Pipeline returns PERMISSION_DENIED_ANSWER when restricted doc wins
        pipeline = RAGPipeline(client=None, db=self.db, embedder=None, generator=None)  # type: ignore[arg-type]
        fake_hits = [
            {"document_id": "doc_hr", "parent_id": "doc_hr:dieu_1", "rerank_score": 0.78, "text": "Bí mật lương"},
        ]
        with patch.object(pipeline, "retrieve", return_value=fake_hits):
            out = pipeline.run(
                "Chính sách lương nội bộ?",
                "phap_luat",
                {"sparse": True, "hierarchical": True, "rerank": True, "final_top_k": 5},
                allowed_doc_ids={"doc_public"},
                active_doc_ids={"doc_public", "doc_hr"},
            )
        self.assertTrue(out["refused"])
        self.assertTrue(out["access_denied"])
        self.assertEqual(out["answer"], PERMISSION_DENIED_ANSWER)
        self.assertEqual(out["citations"], [])

        # Soft-delete -> hidden from list, visible in trash, restorable
        self.assertEqual(
            self.client.delete("/api/documents/doc_hr", headers=staff_headers).status_code,
            204,
        )
        self.assertEqual(
            [d["id"] for d in self.client.get("/api/documents", headers=hr_headers).json()],
            ["doc_public"],
        )
        self.assertEqual(
            [d["id"] for d in self.client.get("/api/documents/trash", headers=staff_headers).json()],
            ["doc_hr"],
        )
        self.assertEqual(
            self.client.post("/api/documents/doc_hr/restore", headers=staff_headers).status_code,
            200,
        )
        self.assertEqual(
            {d["id"] for d in self.client.get("/api/documents", headers=hr_headers).json()},
            {"doc_public", "doc_hr"},
        )

        # Staff CANNOT permanently delete; Admin CAN
        self.assertEqual(
            self.client.delete("/api/documents/doc_hr/permanent", headers=staff_headers).status_code,
            403,
        )
        with patch.object(document_service, "delete_document") as mock_del, patch.object(
            rag_service, "invalidate_bm25"
        ) as mock_inv:
            self.assertEqual(
                self.client.delete("/api/documents/doc_hr/permanent", headers=admin_headers).status_code,
                204,
            )
            mock_del.assert_called_once_with("doc_hr")
            mock_inv.assert_called_once_with("phap_luat")

    def test_pdf_highlight_endpoint(self) -> None:
        self.db.upsert_document("bo_luat_lao_dong_2019", "bo_luat_lao_dong_2019.pdf", "phap_luat", 80)
        res = self.client.get(
            "/api/documents/bo_luat_lao_dong_2019/highlight",
            params={"page": 38, "q": "Thời giờ làm việc bình thường"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("content-type"), "image/png")
        self.assertTrue(res.content.startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
