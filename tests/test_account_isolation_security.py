"""
Security and multi-user account-isolation tests for LEAFSIGHT Phase 6.2.

Verifies:
1. Strict ownership isolation across list, detail, GridFS image, notes, delete,
   bulk-delete, user analytics, CSV export, and PDF export.
2. Defense-in-depth GridFS metadata ownership check rejects mismatched owner IDs.
3. Private API responses emit Cache-Control: private, no-store, max-age=0.
4. Client-supplied user_id cannot override server-derived ownership.
5. Unauthenticated requests are rejected (401) and admin routes reject regular users (403).
"""

from __future__ import annotations

import io
import os
import unittest
from unittest.mock import patch

from bson import ObjectId
from fastapi.testclient import TestClient
from PIL import Image

from backend.auth.config import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from backend.auth.rate_limit import rate_limiter
from backend.db.schemas import (
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_AUTH_TOKENS,
    COLLECTION_PREDICTION_IMAGES,
    COLLECTION_PREDICTIONS,
    COLLECTION_REFRESH_SESSIONS,
    COLLECTION_USERS,
)
from backend.main import app
from backend.predictions.routes import get_prediction_service
from backend.predictions.service import PredictionPersistenceService
from backend.predictions.repository import PredictionRepository
from backend.predictions.storage import GridFSImageStorage
from backend.analytics.routes import get_analytics_service
from backend.analytics.service import AnalyticsService
from backend.analytics.repository import AnalyticsRepository
from tests.test_auth_system import _FakeCollection as _AuthFakeCollection
from tests.test_predictions_persistence import (
    _FakeCollection as _PredFakeCollection,
    _FakeDatabase as _PredFakeDatabase,
    _FakeGridFSBucket,
)
from tests.test_analytics_system import _FakeAggCursor, _run_pipeline


class _FullFakeCollection(_PredFakeCollection):
    async def aggregate(self, pipeline: list[dict]):
        return _FakeAggCursor(_run_pipeline(self.docs, pipeline))


class _MetadataGridFSBucket(_FakeGridFSBucket):
    def __init__(self) -> None:
        super().__init__()
        self.meta: dict[str, dict] = {}

    async def upload_from_stream(self, filename: str, source, metadata=None, **kwargs):
        oid = await super().upload_from_stream(filename, source, metadata=metadata, **kwargs)
        self.meta[str(oid)] = dict(metadata or {})
        return oid

    async def open_download_stream(self, file_id):
        key = str(file_id)
        reader = await super().open_download_stream(file_id)
        meta = dict(self.meta.get(key) or {})

        class _MetaReader:
            metadata = meta

            async def read(self):
                return await reader.read()

        return _MetaReader()


TEST_ENV = {
    "APP_ENV": "development",
    "JWT_SECRET_KEY": "S" * 48,
    "DEV_AUTH_ECHO_TOKENS": "false",
    "SMTP_HOST": "",
    "CORS_ORIGINS": "http://localhost:5173,http://127.0.0.1:5173",
    "AUTH_COOKIE_SECURE": "false",
}


def _make_png_bytes(color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return buf.getvalue()


class _UnifiedFakeDB(_PredFakeDatabase):
    """Supports auth + predictions + GridFS metadata + analytics aggregations in one DB."""

    def __init__(self) -> None:
        super().__init__()
        self.collections[COLLECTION_USERS] = _FullFakeCollection(unique_fields=("email",))
        self.collections[COLLECTION_PREDICTIONS] = _FullFakeCollection()
        self.collections[COLLECTION_PREDICTION_IMAGES] = _PredFakeCollection()
        self.collections[COLLECTION_REFRESH_SESSIONS] = _AuthFakeCollection(unique_fields=("token_hash",))
        self.collections[COLLECTION_AUTH_TOKENS] = _AuthFakeCollection(unique_fields=("token_hash",))
        self.collections[COLLECTION_ADMIN_ACTIVITY] = _FullFakeCollection()


class TestMultiUserDataIsolation(unittest.TestCase):
    def setUp(self) -> None:
        rate_limiter.reset()
        self.fake_db = _UnifiedFakeDB()
        self.fake_bucket = _MetadataGridFSBucket()
        self.env_patch = patch.dict(os.environ, TEST_ENV, clear=False)
        self.env_patch.start()
        self.auth_db_patch = patch("backend.auth.dependencies.get_db", return_value=self.fake_db)
        self.auth_db_patch.start()

        app.dependency_overrides[get_prediction_service] = lambda: PredictionPersistenceService(
            repo=PredictionRepository(self.fake_db),
            storage=GridFSImageStorage(bucket=self.fake_bucket),
        )
        app.dependency_overrides[get_analytics_service] = lambda: AnalyticsService(
            repo=AnalyticsRepository(self.fake_db),
        )

        self.explain_patch = patch(
            "backend.predictions.service.ExplainabilityService.explain",
            return_value={
                "prediction": "Blast",
                "confidence": 0.91,
                "probabilities": {
                    "Bacterialblight": 0.03,
                    "Blast": 0.91,
                    "Brownspot": 0.04,
                    "Tungro": 0.02,
                },
                "heatmap_base64": "ZmFrZQ==",
                "pure_heatmap_base64": "ZmFrZQ==",
                "description": "Attention overlay",
            },
        )
        self.explain_patch.start()

        fake_inf = type("FakeInf", (), {"model": object(), "device": "cpu"})()
        self.inf_patch = patch("backend.predictions.service.get_inference_service", return_value=fake_inf)
        self.inf_patch.start()

        self.client_a = TestClient(app, base_url="http://localhost:5173")
        self.client_b = TestClient(app, base_url="http://localhost:5173")
        self.anon = TestClient(app, base_url="http://localhost:5173")

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.inf_patch.stop()
        self.explain_patch.stop()
        self.auth_db_patch.stop()
        self.env_patch.stop()
        rate_limiter.reset()

    def _csrf(self, client: TestClient) -> dict[str, str]:
        tok = client.cookies.get(CSRF_COOKIE_NAME)
        if not tok:
            tok = client.get("/api/auth/csrf").json()["csrf_token"]
        return {CSRF_HEADER_NAME: tok, "Origin": "http://localhost:5173"}

    def _register_and_login(self, client: TestClient, email: str, name: str, store_images: bool = True) -> str:
        reg = client.post(
            "/api/auth/register",
            json={"full_name": name, "email": email, "password": "StrongPass123!"},
            headers=self._csrf(client),
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        login = client.post(
            "/api/auth/login",
            json={"email": email, "password": "StrongPass123!"},
            headers=self._csrf(client),
        )
        self.assertEqual(login.status_code, 200, login.text)
        uid = login.json()["user"]["id"]
        if store_images:
            upd = client.patch("/api/auth/me", json={"store_images": True}, headers=self._csrf(client))
            self.assertEqual(upd.status_code, 200, upd.text)
        return uid

    def test_full_cross_account_isolation_matrix(self) -> None:
        uid_a = self._register_and_login(self.client_a, "alice@iso.local", "Alice A")
        uid_b = self._register_and_login(self.client_b, "bob@iso.local", "Bob B")

        # Client attempts to spoof ownership via extra user_id form field — must be ignored!
        img_a = _make_png_bytes((20, 180, 40))
        rec_a = self.client_a.post(
            "/api/predictions",
            files={"file": ("alice_secret.png", img_a, "image/png")},
            data={"source_type": "upload", "user_id": uid_b},
            headers=self._csrf(self.client_a),
        )
        self.assertEqual(rec_a.status_code, 201, rec_a.text)
        id_a = rec_a.json()["record"]["id"]
        stored_a = next(d for d in self.fake_db[COLLECTION_PREDICTIONS].docs if str(d["_id"]) == id_a)
        self.assertEqual(str(stored_a["user_id"]), uid_a)

        img_b = _make_png_bytes((210, 100, 30))
        rec_b = self.client_b.post(
            "/api/predictions",
            files={"file": ("bob_secret.png", img_b, "image/png")},
            data={"source_type": "upload"},
            headers=self._csrf(self.client_b),
        )
        self.assertEqual(rec_b.status_code, 201, rec_b.text)
        id_b = rec_b.json()["record"]["id"]

        # List isolation & private no-store Cache-Control header
        la = self.client_a.get("/api/predictions")
        lb = self.client_b.get("/api/predictions")
        self.assertEqual([i["id"] for i in la.json()["items"]], [id_a])
        self.assertEqual([i["id"] for i in lb.json()["items"]], [id_b])
        self.assertIn("no-store", (la.headers.get("cache-control") or "").lower())
        self.assertIn("private", (la.headers.get("cache-control") or "").lower())

        # Cross-account detail, image, notes, delete all return 404 (no existence leak)
        for attacker, target_id, target_name in [
            (self.client_a, id_b, "B"),
            (self.client_b, id_a, "A"),
        ]:
            self.assertEqual(attacker.get(f"/api/predictions/{target_id}").status_code, 404, f"detail leak {target_name}")
            self.assertEqual(attacker.get(f"/api/predictions/{target_id}/image").status_code, 404, f"image leak {target_name}")
            self.assertEqual(
                attacker.patch(f"/api/predictions/{target_id}", json={"user_notes": "tamper"}, headers=self._csrf(attacker)).status_code,
                404,
                f"notes leak {target_name}",
            )
            self.assertEqual(
                attacker.delete(f"/api/predictions/{target_id}", headers=self._csrf(attacker)).status_code,
                404,
                f"delete leak {target_name}",
            )

        # Own image works and sends no-store header
        img_res = self.client_a.get(f"/api/predictions/{id_a}/image")
        self.assertEqual(img_res.status_code, 200)
        self.assertEqual(img_res.content, img_a)
        self.assertIn("no-store", (img_res.headers.get("cache-control") or "").lower())

        # Analytics + CSV + PDF scoped per user + private no-store header
        ana_a = self.client_a.get("/api/analytics?range_preset=30d")
        self.assertEqual(ana_a.status_code, 200)
        self.assertEqual(ana_a.json()["overview"]["total_predictions"], 1)
        self.assertIn("no-store", (ana_a.headers.get("cache-control") or "").lower())

        csv_a = self.client_a.get("/api/analytics/export/csv?range_preset=30d")
        self.assertEqual(csv_a.status_code, 200)
        self.assertIn("no-store", (csv_a.headers.get("cache-control") or "").lower())
        self.assertIn("Total Predictions (Period),1", csv_a.text)

        pdf_a = self.client_a.get("/api/analytics/export/pdf?range_preset=30d")
        self.assertEqual(pdf_a.status_code, 200)
        self.assertTrue(pdf_a.content.startswith(b"%PDF"))
        self.assertIn("no-store", (pdf_a.headers.get("cache-control") or "").lower())

        # Regular user forbidden on all admin routes
        for route in ("/api/admin/users", "/api/admin/activity", "/api/admin/analytics", "/api/admin/analytics/export/csv", "/api/admin/analytics/export/pdf"):
            self.assertEqual(self.client_a.get(route).status_code, 403, f"admin bypass on {route}")

        # Unauthenticated blocked everywhere
        for route in ("/api/auth/me", "/api/predictions", "/api/predictions/stats", f"/api/predictions/{id_a}", f"/api/predictions/{id_a}/image", "/api/analytics", "/api/analytics/export/csv", "/api/analytics/export/pdf", "/api/admin/users", "/api/admin/analytics"):
            self.assertEqual(self.anon.get(route).status_code, 401, f"unauth allowed on {route}")

        # Bulk delete by B deletes only B's record, leaving A's completely intact
        del_b = self.client_b.delete("/api/predictions", headers=self._csrf(self.client_b))
        self.assertEqual(del_b.status_code, 200)
        self.assertEqual(del_b.json()["predictions_deleted"], 1)
        self.assertEqual(self.client_a.get(f"/api/predictions/{id_a}").status_code, 200)
        self.assertEqual(self.client_a.get(f"/api/predictions/{id_a}/image").status_code, 200)
        self.assertEqual(self.client_b.get("/api/predictions").json()["total"], 0)

    def test_gridfs_metadata_owner_mismatch_blocked(self) -> None:
        uid_a = self._register_and_login(self.client_a, "owner@iso.local", "Owner A")
        rec = self.client_a.post(
            "/api/predictions",
            files={"file": ("leaf.png", _make_png_bytes((30, 150, 50)), "image/png")},
            data={"source_type": "upload"},
            headers=self._csrf(self.client_a),
        )
        self.assertEqual(rec.status_code, 201)
        pred_id = rec.json()["record"]["id"]

        # Simulate corrupted/tampered GridFS metadata pointing to another user ID
        for fid, meta in self.fake_bucket.meta.items():
            if meta.get("user_id") == uid_a:
                meta["user_id"] = str(ObjectId())

        # Defense-in-depth must block streaming even when prediction doc matched
        res = self.client_a.get(f"/api/predictions/{pred_id}/image")
        self.assertEqual(res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
