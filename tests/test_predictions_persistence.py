"""
Comprehensive offline tests for LEAFSIGHT Phase 4 Prediction Persistence,
GridFS Image Storage, History, Ownership Isolation, and Cleanup Readiness.
"""

from __future__ import annotations

import copy
import io
import os
import re
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from bson import ObjectId
from fastapi.testclient import TestClient
from gridfs.errors import NoFile
from PIL import Image
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from backend.auth.config import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from backend.auth.rate_limit import rate_limiter
from backend.db.schemas import (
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


def _make_png_bytes(color=(34, 139, 34)) -> bytes:
    img = Image.new("RGB", (64, 64), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _matches(doc: dict, query: dict) -> bool:
    for key, expected in query.items():
        actual = doc.get(key)
        if isinstance(expected, dict):
            if "$regex" in expected:
                flags = re.IGNORECASE if "i" in expected.get("$options", "") else 0
                if not actual or not re.search(expected["$regex"], str(actual), flags):
                    return False
                continue
            for op, val in expected.items():
                if op == "$gt":
                    if actual is None or not (actual > val):
                        return False
                elif op == "$ne":
                    if actual == val:
                        return False
                else:
                    raise NotImplementedError(f"Unsupported operator {op}")
        else:
            if actual != expected:
                return False
    return True


class _FakeCursor:
    def __init__(self, docs: list[dict]) -> None:
        self._docs = docs

    def sort(self, field: str, direction: int):
        self._docs.sort(
            key=lambda d: d.get(field) if d.get(field) is not None else datetime.min.replace(tzinfo=timezone.utc),
            reverse=direction < 0,
        )
        return self

    def skip(self, n: int):
        self._docs = self._docs[n:]
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    async def to_list(self, length: int | None = None):
        items = self._docs if length is None else self._docs[:length]
        return [copy.deepcopy(d) for d in items]


class _FakeCollection:
    def __init__(self, unique_fields: tuple[str, ...] = (), unique_compounds: tuple[tuple[str, ...], ...] = ()) -> None:
        self.docs: list[dict] = []
        self.unique_fields = unique_fields
        self.unique_compounds = unique_compounds
        self.fail_next_insert = False

    async def insert_one(self, doc: dict):
        if self.fail_next_insert:
            self.fail_next_insert = False
            raise RuntimeError("Simulated DB write failure")
        for f in self.unique_fields:
            if f in doc and any(d.get(f) == doc[f] for d in self.docs):
                raise DuplicateKeyError(f"Duplicate {f}")
        for comp in self.unique_compounds:
            if all(doc.get(k) is not None for k in comp):
                if any(all(d.get(k) == doc.get(k) for k in comp) for d in self.docs):
                    raise DuplicateKeyError(f"Duplicate compound {comp}")
        stored = copy.deepcopy(doc)
        if "_id" not in stored:
            stored["_id"] = ObjectId()
        self.docs.append(stored)
        return SimpleNamespace(inserted_id=stored["_id"])

    async def find_one(self, query: dict, projection=None):
        for d in self.docs:
            if _matches(d, query):
                return copy.deepcopy(d)
        return None

    async def find_one_and_update(self, query: dict, update: dict, return_document=ReturnDocument.BEFORE):
        for d in self.docs:
            if _matches(d, query):
                before = copy.deepcopy(d)
                for k, v in update.get("$set", {}).items():
                    d[k] = copy.deepcopy(v)
                return copy.deepcopy(d) if return_document == ReturnDocument.AFTER else before
        return None

    async def update_one(self, query: dict, update: dict):
        for d in self.docs:
            if _matches(d, query):
                for k, v in update.get("$set", {}).items():
                    d[k] = copy.deepcopy(v)
                return SimpleNamespace(modified_count=1)
        return SimpleNamespace(modified_count=0)

    async def update_many(self, query: dict, update: dict):
        count = 0
        for d in self.docs:
            if _matches(d, query):
                for k, v in update.get("$set", {}).items():
                    d[k] = copy.deepcopy(v)
                count += 1
        return SimpleNamespace(modified_count=count)

    async def delete_one(self, query: dict):
        for i, d in enumerate(self.docs):
            if _matches(d, query):
                self.docs.pop(i)
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)

    async def count_documents(self, query: dict) -> int:
        return sum(1 for d in self.docs if _matches(d, query))

    def find(self, query: dict, projection=None):
        return _FakeCursor([copy.deepcopy(d) for d in self.docs if _matches(d, query)])


class _FakeGridFSBucket:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.fail_upload = False
        self.fail_delete_ids: set[str] = set()

    async def upload_from_stream(self, filename: str, source, metadata=None, **kwargs):
        if self.fail_upload:
            raise RuntimeError("Simulated GridFS upload failure")
        oid = ObjectId()
        self.files[str(oid)] = source.read()
        return oid

    async def open_download_stream(self, file_id):
        key = str(file_id)
        if key not in self.files:
            raise NoFile("Missing file")
        data = self.files[key]

        class _Reader:
            async def read(self):
                return data

        return _Reader()

    async def delete(self, file_id):
        key = str(file_id)
        if key in self.fail_delete_ids:
            raise RuntimeError("Simulated GridFS delete error")
        if key not in self.files:
            raise NoFile("Already gone")
        self.files.pop(key, None)


class _FakeDatabase:
    def __init__(self) -> None:
        self.collections = {
            COLLECTION_USERS: _FakeCollection(unique_fields=("email",)),
            COLLECTION_REFRESH_SESSIONS: _FakeCollection(unique_fields=("token_hash",)),
            COLLECTION_AUTH_TOKENS: _FakeCollection(unique_fields=("token_hash",)),
            COLLECTION_PREDICTIONS: _FakeCollection(unique_compounds=(("user_id", "idempotency_key"),)),
            COLLECTION_PREDICTION_IMAGES: _FakeCollection(),
        }

    def __getitem__(self, name: str):
        return self.collections[name]


TEST_ENV = {
    "APP_ENV": "development",
    "JWT_SECRET_KEY": "B" * 48,
    "DEV_AUTH_ECHO_TOKENS": "true",
    "SMTP_HOST": "",
    "CORS_ORIGINS": "http://localhost:5173,http://127.0.0.1:5173",
    "AUTH_COOKIE_SECURE": "false",
}


def _mock_explain_factory(pred_class="Bacterialblight", conf=0.95):
    def _explain(image):
        return {
            "prediction": pred_class,
            "confidence": conf,
            "probabilities": {
                "Bacterialblight": 0.95 if pred_class == "Bacterialblight" else 0.02,
                "Blast": 0.95 if pred_class == "Blast" else 0.02,
                "Brownspot": 0.95 if pred_class == "Brownspot" else 0.01,
                "Tungro": 0.95 if pred_class == "Tungro" else 0.0,
            },
            "heatmap_base64": "data:image/png;base64,AAAA",
            "pure_heatmap_base64": "data:image/png;base64,BBBB",
            "description": "Attention rollout output.",
        }

    return _explain


class TestPredictionPersistenceSystem(unittest.TestCase):
    def setUp(self) -> None:
        rate_limiter.reset()
        self.fake_db = _FakeDatabase()
        self.fake_bucket = _FakeGridFSBucket()
        self.fake_service = MagicMock(model=object(), device="cpu")

        self.env_patch = patch.dict(os.environ, TEST_ENV, clear=False)
        self.auth_db_patch = patch("backend.auth.dependencies.get_db", return_value=self.fake_db)
        self.inf_patch = patch("backend.predictions.service.get_inference_service", return_value=self.fake_service)
        self.exp_patch = patch("backend.predictions.service.ExplainabilityService.explain", side_effect=_mock_explain_factory("Bacterialblight", 0.95))

        self.env_patch.start()
        self.auth_db_patch.start()
        self.inf_patch.start()
        self.exp_patch.start()

        app.dependency_overrides[get_prediction_service] = lambda: PredictionPersistenceService(
            repo=PredictionRepository(self.fake_db),
            storage=GridFSImageStorage(bucket=self.fake_bucket),
        )

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.exp_patch.stop()
        self.inf_patch.stop()
        self.auth_db_patch.stop()
        self.env_patch.stop()
        rate_limiter.reset()

    def _create_logged_in_client(self, email: str, *, store_images: bool = False) -> TestClient:
        c = TestClient(app, base_url="http://localhost:5173")
        reg = c.post(
            "/api/auth/register",
            json={"full_name": email.split("@")[0].title(), "email": email, "password": "Password123!"},
        )
        token = reg.json()["dev_token"]
        c.post("/api/auth/verify-email", json={"token": token})
        c.post("/api/auth/login", json={"email": email, "password": "Password123!"})
        if store_images:
            csrf = c.cookies.get(CSRF_COOKIE_NAME)
            c.patch(
                "/api/auth/me",
                json={"store_images": True},
                headers={CSRF_HEADER_NAME: csrf, "Origin": "http://localhost:5173"},
            )
        return c

    def _csrf(self, c: TestClient) -> dict[str, str]:
        return {CSRF_HEADER_NAME: c.cookies.get(CSRF_COOKIE_NAME), "Origin": "http://localhost:5173"}

    def _upload(self, c: TestClient, filename="leaf.png", *, source_type="upload", idempotency_key=None):
        data = {"source_type": source_type}
        if idempotency_key:
            data["idempotency_key"] = idempotency_key
        return c.post(
            "/api/predictions",
            files={"file": (filename, _make_png_bytes(), "image/png")},
            data=data,
            headers=self._csrf(c),
        )

    def test_unauthenticated_access_blocked(self) -> None:
        anon = TestClient(app, base_url="http://localhost:5173")
        self.assertEqual(anon.get("/api/predictions").status_code, 401)
        self.assertEqual(anon.get("/api/predictions/stats").status_code, 401)
        self.assertEqual(anon.post("/api/predictions", files={"file": ("a.png", _make_png_bytes(), "image/png")}).status_code, 401)
        self.assertEqual(anon.delete("/api/predictions").status_code, 401)

    def test_privacy_default_does_not_store_image_and_idempotency_prevents_duplicates(self) -> None:
        c = self._create_logged_in_client("privacy@example.org", store_images=False)
        res = self._upload(c, filename="field_01.png", idempotency_key="idem-key-1")
        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        rec = body["record"]
        self.assertFalse(rec["image_stored"])
        self.assertEqual(rec["image_storage_status"], "not_retained")
        self.assertIsNone(rec["image_url"])
        self.assertEqual(len(self.fake_bucket.files), 0)
        self.assertEqual(len(self.fake_db[COLLECTION_PREDICTION_IMAGES].docs), 0)

        # Retrieving unstored image returns 404 honestly
        self.assertEqual(c.get(f"/api/predictions/{rec['id']}/image").status_code, 404)

        # Retrying with same idempotency_key deduplicates without second record
        dup = self._upload(c, filename="field_01.png", idempotency_key="idem-key-1")
        self.assertEqual(dup.status_code, 201)
        self.assertTrue(dup.json()["deduplicated"])
        self.assertEqual(dup.json()["record"]["id"], rec["id"])
        self.assertEqual(len(self.fake_db[COLLECTION_PREDICTIONS].docs), 1)

    def test_store_images_enabled_uploads_gridfs_and_serves_safely(self) -> None:
        c = self._create_logged_in_client("retain@example.org", store_images=True)
        res = self._upload(c, filename="../../evil/leaf_02.png")
        self.assertEqual(res.status_code, 201, res.text)
        rec = res.json()["record"]
        self.assertTrue(rec["image_stored"])
        self.assertEqual(rec["image_storage_status"], "stored")
        # Client-supplied path traversal stripped cleanly
        self.assertEqual(rec["original_filename"], "leaf_02.png")
        self.assertEqual(len(self.fake_bucket.files), 1)

        img_res = c.get(f"/api/predictions/{rec['id']}/image")
        self.assertEqual(img_res.status_code, 200)
        self.assertEqual(img_res.headers.get("content-type"), "image/png")
        self.assertEqual(img_res.headers.get("x-content-type-options"), "nosniff")
        self.assertIn("private", img_res.headers.get("cache-control", ""))

    def test_gridfs_failure_marks_failed_honestly_and_db_write_failure_returns_500(self) -> None:
        c = self._create_logged_in_client("fail@example.org", store_images=True)
        self.fake_bucket.fail_upload = True
        res = self._upload(c, filename="warn.png")
        self.assertEqual(res.status_code, 201)
        self.assertFalse(res.json()["record"]["image_stored"])
        self.assertEqual(res.json()["record"]["image_storage_status"], "failed")
        self.assertIsNotNone(res.json()["persistence_warning"])

        self.fake_bucket.fail_upload = False
        self.fake_db[COLLECTION_PREDICTIONS].fail_next_insert = True
        db_err = self._upload(c, filename="dberr.png")
        self.assertEqual(db_err.status_code, 500)

    def test_cross_user_isolation_and_invalid_ids_and_malicious_queries(self) -> None:
        user_a = self._create_logged_in_client("usera@example.org", store_images=True)
        user_b = self._create_logged_in_client("userb@example.org", store_images=True)

        rec_a = self._upload(user_a, filename="secret_a.png").json()["record"]

        # User B cannot read, image-fetch, patch notes, or delete User A's prediction
        self.assertEqual(user_b.get(f"/api/predictions/{rec_a['id']}").status_code, 404)
        self.assertEqual(user_b.get(f"/api/predictions/{rec_a['id']}/image").status_code, 404)
        self.assertEqual(
            user_b.patch(f"/api/predictions/{rec_a['id']}", json={"user_notes": "hijack"}, headers=self._csrf(user_b)).status_code,
            404,
        )
        self.assertEqual(user_b.delete(f"/api/predictions/{rec_a['id']}", headers=self._csrf(user_b)).status_code, 404)

        # Invalid ObjectId returns 400
        self.assertEqual(user_a.get("/api/predictions/not-an-object-id").status_code, 400)

        # Malicious filter / sort / regex params handled safely
        self.assertEqual(user_a.get("/api/predictions?predicted_class=$ne").status_code, 400)
        self.assertEqual(user_a.get("/api/predictions?sort=created_at;drop").status_code, 400)
        regex_res = user_a.get("/api/predictions?q=.*([a-z]+)+$")
        self.assertEqual(regex_res.status_code, 200)
        self.assertEqual(regex_res.json()["total"], 0)

    def test_pagination_sorting_filtering_search_and_stats(self) -> None:
        c = self._create_logged_in_client("stats@example.org", store_images=True)

        # Empty state
        empty = c.get("/api/predictions").json()
        self.assertEqual(empty["total"], 0)
        self.assertEqual(empty["items"], [])
        self.assertEqual(c.get("/api/predictions/stats").json()["total_predictions"], 0)

        configs = [
            ("Bacterialblight", 0.91, "plot_a.png"),
            ("Blast", 0.85, "plot_b.png"),
            ("Brownspot", 0.77, "plot_c.png"),
            ("Tungro", 0.99, "tungro_d.png"),
            ("Bacterialblight", 0.95, "plot_e.png"),
        ]
        for cls, conf, name in configs:
            with patch("backend.predictions.service.ExplainabilityService.explain", side_effect=_mock_explain_factory(cls, conf)):
                self.assertEqual(self._upload(c, filename=name).status_code, 201)

        page1 = c.get("/api/predictions?page=1&page_size=2&sort=confidence_desc").json()
        self.assertEqual(page1["total"], 5)
        self.assertEqual(page1["total_pages"], 3)
        self.assertEqual(page1["items"][0]["predicted_class"], "Tungro")
        self.assertEqual(page1["items"][1]["confidence"], 0.95)

        filtered = c.get("/api/predictions?predicted_class=Bacterialblight").json()
        self.assertEqual(filtered["total"], 2)

        searched = c.get("/api/predictions?q=tungro").json()
        self.assertEqual(searched["total"], 1)
        self.assertEqual(searched["items"][0]["original_filename"], "tungro_d.png")

        stats = c.get("/api/predictions/stats").json()
        self.assertEqual(stats["total_predictions"], 5)
        self.assertEqual(stats["images_retained"], 5)
        self.assertEqual(stats["most_frequent_class"], "Bacterialblight")
        self.assertAlmostEqual(stats["mean_confidence"], round((0.91 + 0.85 + 0.77 + 0.99 + 0.95) / 5, 4), places=4)

    def test_deletion_partial_failure_repeated_delete_and_user_wide_cleanup(self) -> None:
        user_a = self._create_logged_in_client("del_a@example.org", store_images=True)
        user_b = self._create_logged_in_client("del_b@example.org", store_images=True)

        rec_a1 = self._upload(user_a, filename="a1.png").json()["record"]
        rec_a2 = self._upload(user_a, filename="a2.png").json()["record"]
        rec_b1 = self._upload(user_b, filename="b1.png").json()["record"]

        # Simulate partial GridFS delete failure on rec_a1 -> parent kept so retry succeeds!
        img_a1_doc = next(d for d in self.fake_db[COLLECTION_PREDICTION_IMAGES].docs if str(d["prediction_id"]) == rec_a1["id"])
        self.fake_bucket.fail_delete_ids.add(img_a1_doc["storage_path"])

        partial = user_a.delete(f"/api/predictions/{rec_a1['id']}", headers=self._csrf(user_a)).json()
        self.assertFalse(partial["deleted"])
        self.assertTrue(partial["partial_failure"])
        self.assertEqual(user_a.get(f"/api/predictions/{rec_a1['id']}").status_code, 200)

        # Clear fault -> retry succeeds cleanly
        self.fake_bucket.fail_delete_ids.clear()
        ok = user_a.delete(f"/api/predictions/{rec_a1['id']}", headers=self._csrf(user_a)).json()
        self.assertTrue(ok["deleted"])
        self.assertEqual(ok["images_deleted"], 1)

        # Repeated delete returns 404
        self.assertEqual(user_a.delete(f"/api/predictions/{rec_a1['id']}", headers=self._csrf(user_a)).status_code, 404)

        # User-wide cleanup deletes User A's remaining record+image and preserves User B's!
        wipe = user_a.delete("/api/predictions", headers=self._csrf(user_a)).json()
        self.assertEqual(wipe["predictions_deleted"], 1)
        self.assertEqual(wipe["images_deleted"], 1)
        self.assertFalse(wipe["partial_failure"])
        self.assertEqual(user_a.get("/api/predictions").json()["total"], 0)
        self.assertEqual(user_b.get(f"/api/predictions/{rec_b1['id']}").status_code, 200)
        self.assertEqual(user_b.get(f"/api/predictions/{rec_b1['id']}/image").status_code, 200)


if __name__ == "__main__":
    unittest.main()
