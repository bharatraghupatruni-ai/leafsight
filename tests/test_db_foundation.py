"""
Tests for LEAFSIGHT Phase 1 MongoDB Atlas database foundation.

Offline unit tests run without Atlas credentials using mocks and schema checks.
Live Atlas integration tests run automatically only when MONGODB_URI is configured.
"""

from __future__ import annotations

import os
import re
import unittest
from datetime import timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from pymongo.errors import DuplicateKeyError, PyMongoError, WriteError

from backend.db import (
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_DISEASES,
    COLLECTION_INDEXES,
    COLLECTION_PREDICTION_IMAGES,
    COLLECTION_PREDICTIONS,
    COLLECTION_USERS,
    COLLECTION_VALIDATORS,
    DISEASE_CODES,
    DISEASE_SEED_DATA,
    build_user_document,
    check_db_health,
    close_db,
    connect_db,
    get_mongo_config,
    initialize_database_foundation,
    normalize_email,
    redact_mongo_uri,
    sanitize_user_profile_update,
    utc_now,
)
from backend.db.config import MongoConfig, MongoConfigError
from backend.db.schemas import ALL_COLLECTIONS

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _parse_frontend_disease_info() -> dict[str, dict[str, str]]:
    """Read DISEASE_INFO directly from frontend/src/config.js to verify seed fidelity."""
    text = (PROJECT_ROOT / "frontend" / "src" / "config.js").read_text(encoding="utf-8")
    result: dict[str, dict[str, str]] = {}
    for code in DISEASE_CODES:
        block_match = re.search(rf"\b{code}\s*:\s*\{{(.*?)\n  \}}", text, re.S)
        assert block_match, f"Missing {code} in frontend/src/config.js"
        block = block_match.group(1)
        fields: dict[str, str] = {}
        for key in ("displayName", "pathogen", "symptoms", "management", "severity", "color"):
            m = re.search(rf'{key}\s*:\s*"([^"]*)"', block)
            assert m, f"Missing {key} in {code}"
            fields[key] = m.group(1)
        result[code] = fields
    return result


class TestMongoDBFoundationOffline(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self) -> None:
        await close_db()

    def test_config_requires_env_var(self) -> None:
        with patch.dict(os.environ, {"MONGODB_URI": ""}, clear=False):
            with self.assertRaises(MongoConfigError):
                get_mongo_config()

    def test_config_rejects_invalid_scheme(self) -> None:
        with self.assertRaises(MongoConfigError):
            get_mongo_config(uri="http://example.com")

    def test_config_reads_env_vars_and_default_db(self) -> None:
        with patch.dict(
            os.environ,
            {
                "MONGODB_URI": "mongodb+srv://user:secret@cluster.example.net/?retryWrites=true",
                "LEAFSIGHT_DB_NAME": "leafsight_test",
            },
            clear=False,
        ):
            cfg = get_mongo_config()
            self.assertEqual(cfg.db_name, "leafsight_test")
            self.assertTrue(cfg.uri.startswith("mongodb+srv://"))

    def test_redact_mongo_uri_strips_credentials_and_query(self) -> None:
        raw = "mongodb+srv://admin:SuperSecretPass!@cluster0.abcde.mongodb.net/mydb?authSource=admin"
        redacted = redact_mongo_uri(raw)
        self.assertNotIn("admin", redacted)
        self.assertNotIn("SuperSecretPass", redacted)
        self.assertNotIn("authSource", redacted)
        self.assertEqual(redacted, "mongodb+srv://<redacted>@cluster0.abcde.mongodb.net")

    def test_disease_seed_matches_frontend_config_exactly(self) -> None:
        frontend_info = _parse_frontend_disease_info()
        self.assertEqual(len(DISEASE_SEED_DATA), 4)
        self.assertEqual([d["code"] for d in DISEASE_SEED_DATA], list(DISEASE_CODES))
        self.assertEqual(len({d["slug"] for d in DISEASE_SEED_DATA}), 4)

        for doc in DISEASE_SEED_DATA:
            src = frontend_info[doc["code"]]
            self.assertEqual(doc["display_name"], src["displayName"])
            self.assertEqual(doc["pathogen"], src["pathogen"])
            self.assertEqual(doc["symptoms"], src["symptoms"])
            self.assertEqual(doc["management"], src["management"])
            self.assertEqual(doc["severity"], src["severity"])
            self.assertEqual(doc["color_hex"], src["color"])
            self.assertEqual(doc["prevention"], "")

    def test_email_normalization_and_user_role_protection(self) -> None:
        self.assertEqual(normalize_email("  Alice.Doe@Example.COM  "), "alice.doe@example.com")
        with self.assertRaises(ValueError):
            normalize_email("not-an-email")

        user_doc = build_user_document(email="  Bob@Example.ORG ", full_name=" Bob ")
        self.assertEqual(user_doc["email"], "bob@example.org")
        self.assertEqual(user_doc["full_name"], "Bob")
        self.assertEqual(user_doc["role"], "user")
        self.assertFalse(user_doc["store_images"])
        self.assertTrue(user_doc["is_active"])
        self.assertEqual(user_doc["created_at"].tzinfo, timezone.utc)
        self.assertEqual(user_doc["updated_at"].tzinfo, timezone.utc)

        # Attempting privilege escalation or immutable field update must be stripped
        sanitized = sanitize_user_profile_update(
            {
                "role": "admin",
                "is_active": False,
                "email": "hacked@example.com",
                "_id": "override",
                "full_name": "Updated Name",
                "store_images": True,
            }
        )
        self.assertEqual(set(sanitized.keys()), {"full_name", "store_images", "updated_at"})
        self.assertEqual(sanitized["updated_at"].tzinfo, timezone.utc)

    def test_validators_and_indexes_cover_all_collections(self) -> None:
        self.assertEqual(set(COLLECTION_VALIDATORS.keys()), set(ALL_COLLECTIONS))
        self.assertEqual(set(COLLECTION_INDEXES.keys()), set(ALL_COLLECTIONS))

        # Unique indexes
        user_idx = {idx.document["name"]: idx.document for idx in COLLECTION_INDEXES[COLLECTION_USERS]}
        self.assertTrue(user_idx["uq_users_email"]["unique"])

        dis_idx = {idx.document["name"]: idx.document for idx in COLLECTION_INDEXES[COLLECTION_DISEASES]}
        self.assertTrue(dis_idx["uq_diseases_code"]["unique"])
        self.assertTrue(dis_idx["uq_diseases_slug"]["unique"])

        # Non-unique query indexes
        self.assertIn(
            "ix_predictions_user_created",
            {idx.document["name"] for idx in COLLECTION_INDEXES[COLLECTION_PREDICTIONS]},
        )
        self.assertEqual(
            {idx.document["name"] for idx in COLLECTION_INDEXES[COLLECTION_PREDICTION_IMAGES]},
            {"ix_prediction_images_prediction", "ix_prediction_images_user"},
        )
        self.assertIn(
            "ix_admin_activity_admin_created",
            {idx.document["name"] for idx in COLLECTION_INDEXES[COLLECTION_ADMIN_ACTIVITY]},
        )

        # Normalized email regex rejects uppercase & whitespace
        email_pat = COLLECTION_VALIDATORS[COLLECTION_USERS]["$jsonSchema"]["properties"]["email"]["pattern"]
        self.assertIsNotNone(re.match(email_pat, "user@example.com"))
        self.assertIsNone(re.match(email_pat, "User@example.com"))
        self.assertIsNone(re.match(email_pat, " user@example.com"))

        # Disease validator matches exact 4 classes
        self.assertEqual(
            COLLECTION_VALIDATORS[COLLECTION_DISEASES]["$jsonSchema"]["properties"]["code"]["enum"],
            list(DISEASE_CODES),
        )
        self.assertEqual(
            COLLECTION_VALIDATORS[COLLECTION_PREDICTIONS]["$jsonSchema"]["properties"]["predicted_class"]["enum"],
            list(DISEASE_CODES),
        )

    async def test_health_unconfigured_when_env_missing(self) -> None:
        with patch.dict(os.environ, {"MONGODB_URI": ""}, clear=False):
            status = await check_db_health()
        self.assertEqual(status, {"status": "unconfigured", "connected": False, "database": None})

    async def test_single_client_reuse_health_and_shutdown(self) -> None:
        mock_client = MagicMock()
        mock_client.admin.command = AsyncMock(return_value={"ok": 1})
        mock_client.close = AsyncMock()
        mock_db = MagicMock()
        mock_db.name = "leafsight"
        mock_client.__getitem__.return_value = mock_db

        cfg = MongoConfig(uri="mongodb+srv://u:p@cluster.example.net/", db_name="leafsight")
        with patch("backend.db.client.AsyncMongoClient", return_value=mock_client) as ctor:
            db1 = await connect_db(cfg)
            db2 = await connect_db(cfg)
            self.assertIs(db1, db2)
            self.assertEqual(ctor.call_count, 1)

            health = await check_db_health()
            self.assertEqual(health, {"status": "ok", "connected": True, "database": "leafsight"})

            await close_db()
            mock_client.close.assert_awaited_once()

    async def test_connection_failure_hides_credentials(self) -> None:
        mock_client = MagicMock()
        mock_client.admin.command = AsyncMock(side_effect=PyMongoError("auth failed for secret123"))
        mock_client.close = AsyncMock()

        cfg = MongoConfig(uri="mongodb+srv://myuser:SuperSecret123@cluster.example.net/", db_name="leafsight")
        with patch("backend.db.client.AsyncMongoClient", return_value=mock_client):
            with self.assertRaises(RuntimeError) as ctx:
                await connect_db(cfg)
        msg = str(ctx.exception)
        self.assertNotIn("SuperSecret123", msg)
        self.assertNotIn("myuser", msg)
        self.assertNotIn("secret123", msg)
        mock_client.close.assert_awaited_once()

    async def test_seed_and_setup_orchestration_mocked(self) -> None:
        mock_db = MagicMock()
        mock_db.name = "leafsight"
        mock_db.list_collection_names = AsyncMock(return_value=[COLLECTION_USERS])
        mock_db.create_collection = AsyncMock()
        mock_db.command = AsyncMock(return_value={"ok": 1})

        mock_cols = {}
        for name in ALL_COLLECTIONS:
            c = MagicMock()
            c.create_indexes = AsyncMock(return_value=[idx.document["name"] for idx in COLLECTION_INDEXES[name]])
            c.update_one = AsyncMock()
            mock_cols[name] = c
        mock_db.__getitem__.side_effect = lambda key: mock_cols[key]

        summary = await initialize_database_foundation(mock_db)
        self.assertEqual(set(summary["collections"]), set(ALL_COLLECTIONS))
        self.assertEqual(summary["diseases_seeded"], 4)
        # users existed -> collMod; other 6 created (including refresh_sessions & auth_tokens)
        mock_db.command.assert_awaited_once()
        self.assertEqual(mock_db.create_collection.await_count, 6)
        self.assertEqual(mock_cols[COLLECTION_DISEASES].update_one.await_count, 4)

        # Confirm UTC timestamp written on every disease seed call
        for call in mock_cols[COLLECTION_DISEASES].update_one.await_args_list:
            doc = call.args[1]["$set"]
            self.assertEqual(doc["updated_at"].tzinfo, timezone.utc)

    def test_gitignore_tracks_env_example_and_ignores_env(self) -> None:
        gi = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn(".env", gi)
        self.assertIn(".env.*", gi)
        self.assertIn("!.env.example", gi)
        self.assertTrue((PROJECT_ROOT / ".env.example").is_file())


@unittest.skipUnless(
    bool(os.getenv("MONGODB_URI", "").strip()),
    "Live MongoDB Atlas test skipped: MONGODB_URI is not configured.",
)
class TestMongoDBAtlasLive(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.db = await connect_db()
        await initialize_database_foundation(self.db)

    async def asyncTearDown(self) -> None:
        await close_db()

    async def test_live_ping_collections_and_disease_seed(self) -> None:
        health = await check_db_health()
        self.assertEqual(health["status"], "ok")
        names = set(await self.db.list_collection_names())
        self.assertTrue(set(ALL_COLLECTIONS).issubset(names))
        self.assertEqual(await self.db[COLLECTION_DISEASES].count_documents({}), 4)

    async def test_live_duplicate_email_and_disease_code_rejected(self) -> None:
        email = "phase1-temp-test@example.invalid"
        doc1 = build_user_document(email=email, full_name="Temp Test")
        await self.db[COLLECTION_USERS].insert_one(doc1)
        try:
            with self.assertRaises(DuplicateKeyError):
                await self.db[COLLECTION_USERS].insert_one(
                    build_user_document(email=email, full_name="Duplicate")
                )
        finally:
            await self.db[COLLECTION_USERS].delete_one({"email": email})

        with self.assertRaises(DuplicateKeyError):
            await self.db[COLLECTION_DISEASES].insert_one(
                {**DISEASE_SEED_DATA[0], "slug": "duplicate-slug-check", "updated_at": utc_now()}
            )

    async def test_live_validator_rejects_invalid_documents(self) -> None:
        with self.assertRaises(WriteError):
            await self.db[COLLECTION_USERS].insert_one(
                {**build_user_document(email="badrole@example.invalid"), "role": "superadmin"}
            )
        with self.assertRaises(WriteError):
            await self.db[COLLECTION_ADMIN_ACTIVITY].insert_one({"action": "missing_admin_id"})
