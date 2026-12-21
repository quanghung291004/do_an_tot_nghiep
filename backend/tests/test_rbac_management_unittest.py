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

    def test_unauthenticated_blocked(self) -> None:
        self.assertEqual(self.client.get("/api/admin/staff").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/activities").status_code, 401)
        self.assertEqual(self.client.delete("/api/documents/missing").status_code, 401)
        self.assertEqual(
            self.client.patch("/api/documents/missing", json={"filename": "a.pdf"}).status_code,
            401,
        )

    def test_admin_staff_rbac_and_activity_log(self) -> None:
        admin_auth = self._login("admin", "Admin@123456")
        admin_headers = {"Authorization": f"Bearer {admin_auth['access_token']}"}
        self.assertEqual(admin_auth["user"]["role"], "admin")

        # Wrong password rejected
        bad = self.client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
        self.assertEqual(bad.status_code, 401)

        # Admin creates staff
        create_res = self.client.post(
            "/api/admin/staff",
            headers=admin_headers,
            json={"username": "staff01", "display_name": "Nhân viên 1", "password": "password123"},
        )
        self.assertEqual(create_res.status_code, 201, create_res.text)
        staff_id = create_res.json()["id"]

        # Staff logs in
        staff_auth = self._login("staff01", "password123")
        staff_headers = {"Authorization": f"Bearer {staff_auth['access_token']}"}
        self.assertEqual(staff_auth["user"]["role"], "staff")

        # Staff cannot access admin-only endpoints
        self.assertEqual(self.client.get("/api/admin/staff", headers=staff_headers).status_code, 403)
        self.assertEqual(self.client.get("/api/admin/activities", headers=staff_headers).status_code, 403)

        # Seed a doc so we can test rename & delete RBAC without touching Qdrant
        self.db.upsert_document("doc_sample", "sample.pdf", "phap_luat", 5)

        # Staff cannot rename document
        self.assertEqual(
            self.client.patch(
                "/api/documents/doc_sample",
                headers=staff_headers,
                json={"filename": "hacked.pdf"},
            ).status_code,
            403,
        )

        # Admin CAN rename document
        rename_res = self.client.patch(
            "/api/documents/doc_sample",
            headers=admin_headers,
            json={"filename": "luat_moi.pdf"},
        )
        self.assertEqual(rename_res.status_code, 200, rename_res.text)
        self.assertEqual(rename_res.json()["filename"], "luat_moi.pdf")

        # Staff deletes doc -> activity logged for Admin
        with patch.object(document_service, "delete_document") as mock_del, patch.object(
            rag_service, "invalidate_bm25"
        ) as mock_inv:
            del_res = self.client.delete("/api/documents/doc_sample", headers=staff_headers)
            self.assertEqual(del_res.status_code, 204)
            mock_del.assert_called_once_with("doc_sample")
            mock_inv.assert_called_once_with("phap_luat")

        # Admin sees unread staff activity
        act_res = self.client.get("/api/admin/activities?staff_only=true", headers=admin_headers)
        self.assertEqual(act_res.status_code, 200)
        self.assertEqual(act_res.json()["unread_count"], 1)
        self.assertEqual(act_res.json()["items"][0]["action"], "delete")
        self.assertEqual(act_res.json()["items"][0]["actor_username"], "staff01")

        # Mark read
        read_res = self.client.post("/api/admin/activities/read-all", headers=admin_headers)
        self.assertEqual(read_res.status_code, 200)
        self.assertEqual(read_res.json()["unread_count"], 0)

        # Lock staff -> existing token & login rejected
        lock_res = self.client.patch(
            f"/api/admin/staff/{staff_id}",
            headers=admin_headers,
            json={"is_active": False},
        )
        self.assertEqual(lock_res.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me", headers=staff_headers).status_code, 401)
        self.assertEqual(
            self.client.post(
                "/api/auth/login", json={"username": "staff01", "password": "password123"}
            ).status_code,
            403,
        )

        # Admin deletes staff
        self.assertEqual(
            self.client.delete(f"/api/admin/staff/{staff_id}", headers=admin_headers).status_code,
            204,
        )
        self.assertEqual(self.client.get("/api/admin/staff", headers=admin_headers).json(), [])


if __name__ == "__main__":
    unittest.main()
