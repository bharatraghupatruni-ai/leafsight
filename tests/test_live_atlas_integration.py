"""
Live MongoDB Atlas Integration Test Suite for LEAFSIGHT Phase 6.

Runs ONLY when MONGODB_URI is configured locally in .env or environment variables.
Always targets an isolated test database (LEAFSIGHT_TEST_DB_NAME, default
'leafsight_qa_test') and removes every record it creates during tearDown so no
real user data is ever modified.
"""

from __future__ import annotations

import io
import os
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from backend.analytics.repository import AnalyticsRepository
from backend.analytics.routes import get_analytics_service
from backend.analytics.service import AnalyticsService
from backend.auth.config import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from backend.auth.rate_limit import rate_limiter
from backend.db import (
    COLLECTION_DISEASES,
    COLLECTION_USERS,
    close_db,
    connect_db,
    get_mongo_config,
    initialize_database_foundation,
)
from backend.db.schemas import ALL_COLLECTIONS
from backend.db.config import MongoConfig
from backend.main import app
from backend.predictions.repository import PredictionRepository
from backend.predictions.routes import get_prediction_service
from backend.predictions.service import PredictionPersistenceService
from backend.predictions.storage import GridFSImageStorage


def _make_png(color=(20, 120, 40)) -> bytes:
    img = Image.new("RGB", (64, 64), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


_HAS_ATLAS_URI = bool(os.getenv("MONGODB_URI", "").strip())


@unittest.skipUnless(
    _HAS_ATLAS_URI,
    "Live Atlas integration tests skipped: MONGODB_URI is not configured in local environment or .env.",
)
class TestLiveMongoDBAtlasIntegration(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        rate_limiter.reset()
        base_cfg = get_mongo_config()
        test_db_name = os.getenv("LEAFSIGHT_TEST_DB_NAME", "leafsight_qa_test").strip()
        if test_db_name == base_cfg.db_name:
            raise RuntimeError(
                "Refusing to run destructive QA cleanup against primary database; set LEAFSIGHT_TEST_DB_NAME."
            )
        self.cfg = MongoConfig(uri=base_cfg.uri, db_name=test_db_name)
        self.db = await connect_db(self.cfg)
        await initialize_database_foundation(self.db)
        self.env_patch = patch.dict(
            os.environ,
            {
                "APP_ENV": "development",
                "JWT_SECRET_KEY": os.getenv("JWT_SECRET_KEY") or ("L" * 48),
                "DEV_AUTH_ECHO_TOKENS": "true",
                "SMTP_HOST": "",
                "AUTH_COOKIE_SECURE": "false",
            },
            clear=False,
        )
        self.env_patch.start()
        self.inf_patch = patch(
            "backend.predictions.service.get_inference_service",
            return_value=MagicMock(model=object(), device="cpu"),
        )
        self.exp_patch = patch(
            "backend.predictions.service.ExplainabilityService.explain",
            return_value={
                "prediction": "Bacterialblight",
                "confidence": 0.96,
                "probabilities": {"Bacterialblight": 0.96, "Blast": 0.02, "Brownspot": 0.01, "Tungro": 0.01},
                "heatmap_base64": "data:image/png;base64,AAAA",
                "pure_heatmap_base64": "data:image/png;base64,BBBB",
                "description": "Live QA mock explain.",
            },
        )
        self.inf_patch.start()
        self.exp_patch.start()
        app.dependency_overrides[get_prediction_service] = lambda: PredictionPersistenceService(
            repo=PredictionRepository(self.db),
            storage=GridFSImageStorage(),
        )
        app.dependency_overrides[get_analytics_service] = lambda: AnalyticsService(
            repo=AnalyticsRepository(self.db),
        )

    async def asyncTearDown(self) -> None:
        app.dependency_overrides.clear()
        self.exp_patch.stop()
        self.inf_patch.stop()
        self.env_patch.stop()
        # Remove only QA records created under @qa-invalid.local emails
        try:
            qa_users = await self.db[COLLECTION_USERS].find(
                {"email": {"$regex": r"@qa-invalid\.local$"}}
            ).to_list(length=100)
            psvc = PredictionPersistenceService(repo=PredictionRepository(self.db), storage=GridFSImageStorage())
            for u in qa_users:
                await psvc.delete_all_user_predictions_and_images(user_id=u["_id"])
                await self.db["refresh_sessions"].delete_many({"user_id": u["_id"]})
                await self.db["auth_tokens"].delete_many({"user_id": u["_id"]})
                await self.db[COLLECTION_USERS].delete_one({"_id": u["_id"]})
        finally:
            await close_db()
            rate_limiter.reset()

    async def test_live_atlas_full_lifecycle(self) -> None:
        names = set(await self.db.list_collection_names())
        for col in ALL_COLLECTIONS:
            self.assertIn(col, names)
        self.assertEqual(await self.db[COLLECTION_DISEASES].count_documents({}), 4)

        client = TestClient(app, base_url="http://localhost:5173")
        email = "phase6-qa@qa-invalid.local"
        reg = client.post("/api/auth/register", json={"full_name": "QA User", "email": email, "password": "QaPassword123!"})
        self.assertEqual(reg.status_code, 201, reg.text)
        self.assertIsNone(reg.json()["dev_token"])
        self.assertEqual(client.post("/api/auth/login", json={"email": email, "password": "QaPassword123!"}).status_code, 200)

        csrf = {CSRF_HEADER_NAME: client.cookies.get(CSRF_COOKIE_NAME), "Origin": "http://localhost:5173"}
        # Enable image retention and verify GridFS byte-for-byte roundtrip
        self.assertEqual(client.patch("/api/auth/me", json={"store_images": True}, headers=csrf).status_code, 200)
        raw_png = _make_png((10, 180, 70))
        created = client.post(
            "/api/predictions",
            files={"file": ("qa_leaf.png", raw_png, "image/png")},
            data={"source_type": "upload", "idempotency_key": "qa-live-idem-1"},
            headers=csrf,
        )
        self.assertEqual(created.status_code, 201, created.text)
        rec_id = created.json()["record"]["id"]
        self.assertTrue(created.json()["record"]["image_stored"])

        img_res = client.get(f"/api/predictions/{rec_id}/image")
        self.assertEqual(img_res.status_code, 200)
        self.assertEqual(img_res.content, raw_png)

        # Idempotency check
        dup = client.post(
            "/api/predictions",
            files={"file": ("qa_leaf.png", raw_png, "image/png")},
            data={"source_type": "upload", "idempotency_key": "qa-live-idem-1"},
            headers=csrf,
        )
        self.assertTrue(dup.json()["deduplicated"])

        # Live analytics aggregation + CSV/PDF export
        ana = client.get("/api/analytics?range_preset=30d")
        self.assertEqual(ana.status_code, 200, ana.text)
        self.assertEqual(ana.json()["overview"]["total_predictions"], 1)
        self.assertEqual(client.get("/api/analytics/export/csv?range_preset=30d").status_code, 200)
        self.assertTrue(client.get("/api/analytics/export/pdf?range_preset=30d").content.startswith(b"%PDF"))

        # Delete prediction + GridFS cleanup
        deleted = client.delete(f"/api/predictions/{rec_id}", headers=csrf)
        self.assertTrue(deleted.json()["deleted"])
        self.assertEqual(deleted.json()["images_deleted"], 1)
        self.assertEqual(client.get(f"/api/predictions/{rec_id}/image").status_code, 404)


if __name__ == "__main__":
    unittest.main()
