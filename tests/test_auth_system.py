"""
Comprehensive offline tests for LEAFSIGHT Phase 3 Authentication & Account Management.

Uses a deterministic in-memory async MongoDB fake so all FastAPI routes, cookies,
CSRF checks, rate limits, Argon2id hashing, JWT validation, refresh-token rotation,
reuse detection, email verification, password reset, RBAC, and audit logging are
exercised end-to-end without requiring live Atlas or SMTP credentials.
"""

from __future__ import annotations

import copy
import os
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

import backend.auth.dependencies as auth_deps
from backend.auth.config import (
    ACCESS_COOKIE_NAME,
    AuthConfigError,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    REFRESH_COOKIE_NAME,
    get_auth_config,
)
from backend.auth.email import UnconfiguredEmailProvider
from backend.auth.rate_limit import rate_limiter
from backend.auth.security import (
    create_access_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from backend.db.schemas import (
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_AUTH_TOKENS,
    COLLECTION_REFRESH_SESSIONS,
    COLLECTION_USERS,
)
from backend.main import app


# ---------------------------------------------------------------------------
# Minimal in-memory async MongoDB fake (supports unique keys & atomic updates)
# ---------------------------------------------------------------------------

def _matches(doc: dict, query: dict) -> bool:
    for key, expected in query.items():
        actual = doc.get(key)
        if isinstance(expected, dict):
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

    def sort(self, field: str, direction: int) -> "_FakeCursor":
        self._docs.sort(key=lambda d: d.get(field) or datetime.min.replace(tzinfo=timezone.utc), reverse=direction < 0)
        return self

    def skip(self, n: int) -> "_FakeCursor":
        self._docs = self._docs[n:]
        return self

    def limit(self, n: int) -> "_FakeCursor":
        self._docs = self._docs[:n]
        return self

    async def to_list(self, length: int | None = None) -> list[dict]:
        items = self._docs if length is None else self._docs[:length]
        return [copy.deepcopy(d) for d in items]


class _FakeCollection:
    def __init__(self, unique_fields: tuple[str, ...] = ()) -> None:
        self.docs: list[dict] = []
        self.unique_fields = unique_fields

    async def insert_one(self, doc: dict):
        for field in self.unique_fields:
            if field in doc and any(d.get(field) == doc[field] for d in self.docs):
                raise DuplicateKeyError(f"Duplicate key on {field}")
        stored = copy.deepcopy(doc)
        if "_id" not in stored:
            stored["_id"] = ObjectId()
        self.docs.append(stored)
        return SimpleNamespace(inserted_id=stored["_id"])

    async def find_one(self, query: dict) -> dict | None:
        for d in self.docs:
            if _matches(d, query):
                return copy.deepcopy(d)
        return None

    async def find_one_and_update(self, query: dict, update: dict, return_document=ReturnDocument.BEFORE) -> dict | None:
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

    def find(self, query: dict) -> _FakeCursor:
        return _FakeCursor([copy.deepcopy(d) for d in self.docs if _matches(d, query)])


class _FakeDatabase:
    def __init__(self) -> None:
        self.collections = {
            COLLECTION_USERS: _FakeCollection(unique_fields=("email",)),
            COLLECTION_REFRESH_SESSIONS: _FakeCollection(unique_fields=("token_hash",)),
            COLLECTION_AUTH_TOKENS: _FakeCollection(unique_fields=("token_hash",)),
            COLLECTION_ADMIN_ACTIVITY: _FakeCollection(),
        }

    def __getitem__(self, name: str) -> _FakeCollection:
        return self.collections[name]


TEST_ENV = {
    "APP_ENV": "development",
    "JWT_SECRET_KEY": "A" * 48,
    "DEV_AUTH_ECHO_TOKENS": "true",
    "SMTP_HOST": "",
    "CORS_ORIGINS": "http://localhost:5173,http://127.0.0.1:5173",
    "AUTH_COOKIE_SECURE": "false",
}


class TestAuthConfigAndSecurity(unittest.TestCase):
    def test_argon2id_hashing_and_verification(self) -> None:
        h1 = hash_password("StrongPass123")
        h2 = hash_password("StrongPass123")
        self.assertTrue(h1.startswith("$argon2id$"))
        self.assertNotEqual(h1, h2)
        ok, _ = verify_password(h1, "StrongPass123")
        self.assertTrue(ok)
        bad, _ = verify_password(h1, "WrongPass123")
        self.assertFalse(bad)
        none_ok, _ = verify_password(None, "StrongPass123")
        self.assertFalse(none_ok)

    def test_wildcard_cors_rejected(self) -> None:
        with patch.dict(os.environ, {**TEST_ENV, "CORS_ORIGINS": "*"}, clear=False):
            with self.assertRaises(AuthConfigError):
                get_auth_config()

    def test_dev_token_echo_forced_off_in_production(self) -> None:
        with patch.dict(os.environ, {**TEST_ENV, "APP_ENV": "production", "DEV_AUTH_ECHO_TOKENS": "true"}, clear=False):
            cfg = get_auth_config()
            self.assertFalse(cfg.allow_dev_token_echo)

    def test_missing_or_short_secret_rejected(self) -> None:
        with patch.dict(os.environ, {**TEST_ENV, "JWT_SECRET_KEY": "short"}, clear=False):
            with self.assertRaises(AuthConfigError):
                get_auth_config()


class TestAuthEndpointsEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        rate_limiter.reset()
        self.fake_db = _FakeDatabase()
        self.env_patch = patch.dict(os.environ, TEST_ENV, clear=False)
        self.env_patch.start()
        self.db_patch = patch("backend.auth.dependencies.get_db", return_value=self.fake_db)
        self.db_patch.start()
        self.client = TestClient(app, base_url="http://localhost:5173")

    def tearDown(self) -> None:
        self.db_patch.stop()
        self.env_patch.stop()
        rate_limiter.reset()

    def _csrf_headers(self, client: TestClient | None = None) -> dict[str, str]:
        c = client or self.client
        csrf = c.cookies.get(CSRF_COOKIE_NAME)
        if not csrf:
            res = c.get("/api/auth/csrf")
            csrf = res.json()["csrf_token"]
        return {CSRF_HEADER_NAME: csrf, "Origin": "http://localhost:5173"}

    def _register_and_verify(self, email: str, password: str = "Research123!", full_name: str = "Dr. Leaf") -> None:
        reg = self.client.post(
            "/api/auth/register",
            json={
                "full_name": full_name,
                "email": email,
                "password": password,
                "confirm_password": password,
                "terms_accepted": True,
            },
            headers={"Origin": "http://localhost:5173"},
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        data = reg.json()
        self.assertIsNone(data["email_sent"])
        self.assertEqual(data["email_provider"], "disabled")
        self.assertIsNone(data["dev_token"])

    def test_register_validation_role_injection_and_duplicate_protection(self) -> None:
        # Injecting role='admin' must fail strict validation (422)
        bad_role = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Attacker",
                "email": "attacker@example.org",
                "password": "Password123",
                "role": "admin",
            },
        )
        self.assertEqual(bad_role.status_code, 422)

        # Weak password rejected
        weak = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Weak User",
                "email": "weak@example.org",
                "password": "onlyletters",
            },
        )
        self.assertEqual(weak.status_code, 400)

        # Valid registration
        r1 = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Alice Field",
                "email": "  ALICE@Example.ORG ",
                "password": "Password123",
                "confirm_password": "Password123",
            },
        )
        self.assertEqual(r1.status_code, 201)
        stored = self.fake_db[COLLECTION_USERS].docs[0]
        self.assertEqual(stored["email"], "alice@example.org")
        self.assertEqual(stored["role"], "user")
        self.assertTrue(stored["password_hash"].startswith("$argon2id$"))
        self.assertNotIn("Password123", stored["password_hash"])
        self.assertTrue(stored["email_verified"])

        # Duplicate registration returns generic 201 and does not leak token or create second user
        r2 = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Alice Clone",
                "email": "alice@example.org",
                "password": "AnotherPassword99",
                "confirm_password": "AnotherPassword99",
            },
        )
        self.assertEqual(r2.status_code, 201)
        self.assertIsNone(r2.json()["dev_token"])
        self.assertEqual(len(self.fake_db[COLLECTION_USERS].docs), 1)

    def test_immediate_login_without_smtp_and_verify_token_single_use_and_expiry(self) -> None:
        reg = self.client.post(
            "/api/auth/register",
            json={"full_name": "Bob", "email": "bob@example.org", "password": "Password123"},
        )
        self.assertEqual(reg.status_code, 201)
        self.assertIsNone(reg.json()["email_sent"])
        self.assertEqual(reg.json()["email_provider"], "disabled")

        # Login succeeds immediately without SMTP or email verification step
        login = self.client.post(
            "/api/auth/login",
            json={"email": "bob@example.org", "password": "Password123"},
        )
        self.assertEqual(login.status_code, 200, login.text)

        # Single-use verification token endpoint still enforces single-use and expiry
        valid_tok = "valid-manual-token-value-123456"
        self.fake_db[COLLECTION_AUTH_TOKENS].docs.append(
            {
                "user_id": self.fake_db[COLLECTION_USERS].docs[0]["_id"],
                "purpose": "email_verification",
                "token_hash": hash_opaque_token(valid_tok),
                "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
                "used_at": None,
                "created_at": datetime.now(timezone.utc),
            }
        )
        v1 = self.client.post("/api/auth/verify-email", json={"token": valid_tok}, headers=self._csrf_headers())
        self.assertEqual(v1.status_code, 200)

        # Reusing verification token fails
        v2 = self.client.post("/api/auth/verify-email", json={"token": valid_tok}, headers=self._csrf_headers())
        self.assertEqual(v2.status_code, 400)

        # Expired token fails
        tok_doc = {
            "user_id": self.fake_db[COLLECTION_USERS].docs[0]["_id"],
            "purpose": "email_verification",
            "token_hash": hash_opaque_token("expired-token-value-123456"),
            "expires_at": datetime.now(timezone.utc) - timedelta(minutes=5),
            "used_at": None,
            "created_at": datetime.now(timezone.utc) - timedelta(hours=25),
        }
        self.fake_db[COLLECTION_AUTH_TOKENS].docs.append(tok_doc)
        v_exp = self.client.post("/api/auth/verify-email", json={"token": "expired-token-value-123456"}, headers=self._csrf_headers())
        self.assertEqual(v_exp.status_code, 400)

    def test_login_cookies_refresh_rotation_reuse_detection_and_logout(self) -> None:
        self._register_and_verify("carol@example.org", "CarolPass123!")

        # Bad password rejected
        bad = self.client.post(
            "/api/auth/login",
            json={"email": "carol@example.org", "password": "WrongPassword1"},
        )
        self.assertEqual(bad.status_code, 401)

        # Valid login issues HttpOnly cookies
        login = self.client.post(
            "/api/auth/login",
            json={"email": "carol@example.org", "password": "CarolPass123!"},
            headers={"Origin": "http://localhost:5173"},
        )
        self.assertEqual(login.status_code, 200, login.text)
        body = login.json()
        self.assertNotIn("password_hash", body["user"])
        self.assertEqual(body["user"]["role"], "user")
        set_cookies = login.headers.get_list("set-cookie")
        self.assertTrue(any("ls_access=" in c and "httponly" in c.lower() for c in set_cookies))
        self.assertTrue(any("ls_refresh=" in c and "httponly" in c.lower() and "path=/api/auth" in c.lower() for c in set_cookies))

        old_refresh = self.client.cookies.get(REFRESH_COOKIE_NAME)
        self.assertTrue(old_refresh)

        # /api/auth/me succeeds with cookie
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], "carol@example.org")

        # Refresh rotates token
        ref = self.client.post("/api/auth/refresh", headers=self._csrf_headers())
        self.assertEqual(ref.status_code, 200, ref.text)
        new_refresh = self.client.cookies.get(REFRESH_COOKIE_NAME)
        self.assertNotEqual(old_refresh, new_refresh)

        # Reuse detection: replaying old refresh token fails and revokes ENTIRE family
        replay_client = TestClient(app, base_url="http://localhost:5173")
        replay_client.cookies.set(REFRESH_COOKIE_NAME, old_refresh, path="/api/auth")
        replay_client.cookies.set(CSRF_COOKIE_NAME, self.client.cookies.get(CSRF_COOKIE_NAME), path="/")
        replay = replay_client.post(
            "/api/auth/refresh",
            headers={CSRF_HEADER_NAME: self.client.cookies.get(CSRF_COOKIE_NAME), "Origin": "http://localhost:5173"},
        )
        self.assertEqual(replay.status_code, 401)

        # Now even the newer token in the same family must be rejected
        self.client.cookies.clear()
        self.client.cookies.set(REFRESH_COOKIE_NAME, new_refresh, path="/api/auth")
        self.client.cookies.set(CSRF_COOKIE_NAME, "csrf-check", path="/")
        after_reuse = self.client.post(
            "/api/auth/refresh",
            headers={CSRF_HEADER_NAME: "csrf-check", "Origin": "http://localhost:5173"},
        )
        self.assertEqual(after_reuse.status_code, 401)

        # Fresh login + logout revokes session
        self.client.cookies.clear()
        self.client.post("/api/auth/login", json={"email": "carol@example.org", "password": "CarolPass123!"})
        saved_refresh = self.client.cookies.get(REFRESH_COOKIE_NAME)
        out = self.client.post("/api/auth/logout", headers=self._csrf_headers())
        self.assertEqual(out.status_code, 200)

        post_logout_client = TestClient(app, base_url="http://localhost:5173")
        post_logout_client.cookies.set(REFRESH_COOKIE_NAME, saved_refresh, path="/api/auth")
        post_logout_client.cookies.set(CSRF_COOKIE_NAME, "x", path="/")
        self.assertEqual(
            post_logout_client.post(
                "/api/auth/refresh",
                headers={CSRF_HEADER_NAME: "x", "Origin": "http://localhost:5173"},
            ).status_code,
            401,
        )

    def test_expired_access_token_rejected(self) -> None:
        self._register_and_verify("exp@example.org", "ExpirePass1!")
        user_id = str(self.fake_db[COLLECTION_USERS].docs[0]["_id"])
        cfg = get_auth_config()
        old_time = datetime.now(timezone.utc) - timedelta(hours=2)
        expired_jwt, _ = create_access_token(user_id=user_id, role="user", config=cfg, now=old_time)

        res = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_jwt}"})
        self.assertEqual(res.status_code, 401)

    def test_forgot_reset_password_and_session_revocation(self) -> None:
        self._register_and_verify("dave@example.org", "OldPass123!")
        self.client.post("/api/auth/login", json={"email": "dave@example.org", "password": "OldPass123!"})
        old_refresh = self.client.cookies.get(REFRESH_COOKIE_NAME)

        # Unknown email gives generic 200 with no token (send CSRF since client holds auth cookies)
        unknown = self.client.post(
            "/api/auth/forgot-password",
            json={"email": "nobody@example.org"},
            headers=self._csrf_headers(),
        )
        self.assertEqual(unknown.status_code, 200)
        self.assertIsNone(unknown.json()["dev_token"])

        # Real email generates dev token (smtp unconfigured)
        forgot = self.client.post(
            "/api/auth/forgot-password",
            json={"email": "dave@example.org"},
            headers=self._csrf_headers(),
        )
        self.assertEqual(forgot.status_code, 200)
        self.assertFalse(forgot.json()["email_sent"])
        reset_token = forgot.json()["dev_token"]
        self.assertTrue(reset_token)

        # Reset succeeds
        rst = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": reset_token,
                "new_password": "NewPass456!",
                "confirm_password": "NewPass456!",
            },
            headers=self._csrf_headers(),
        )
        self.assertEqual(rst.status_code, 200)

        # Reuse of reset token fails
        rst2 = self.client.post(
            "/api/auth/reset-password",
            json={"token": reset_token, "new_password": "ThirdPass789!"},
            headers=self._csrf_headers(),
        )
        self.assertEqual(rst2.status_code, 400)

        # Old refresh session was revoked
        c2 = TestClient(app, base_url="http://localhost:5173")
        c2.cookies.set(REFRESH_COOKIE_NAME, old_refresh, path="/api/auth")
        c2.cookies.set(CSRF_COOKIE_NAME, "abc", path="/")
        self.assertEqual(
            c2.post("/api/auth/refresh", headers={CSRF_HEADER_NAME: "abc"}).status_code,
            401,
        )

        # Old password rejected, new password accepted
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={"email": "dave@example.org", "password": "OldPass123!"},
                headers=self._csrf_headers(),
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={"email": "dave@example.org", "password": "NewPass456!"},
                headers=self._csrf_headers(),
            ).status_code,
            200,
        )

    def test_profile_update_password_change_and_role_escalation_blocked(self) -> None:
        self._register_and_verify("erin@example.org", "ErinPass123!")
        self.client.post("/api/auth/login", json={"email": "erin@example.org", "password": "ErinPass123!"})

        # Injecting role='admin' in PATCH /api/auth/me rejected (422)
        esc = self.client.patch(
            "/api/auth/me",
            json={"full_name": "Erin", "role": "admin"},
            headers=self._csrf_headers(),
        )
        self.assertEqual(esc.status_code, 422)

        # Valid profile update
        upd = self.client.patch(
            "/api/auth/me",
            json={"full_name": "Dr. Erin Chen", "store_images": True},
            headers=self._csrf_headers(),
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["full_name"], "Dr. Erin Chen")
        self.assertTrue(upd.json()["store_images"])

        # Change password with wrong current fails
        bad_pw = self.client.post(
            "/api/auth/change-password",
            json={"current_password": "Wrong123!", "new_password": "BetterPass99!"},
            headers=self._csrf_headers(),
        )
        self.assertEqual(bad_pw.status_code, 400)

        # Valid change password succeeds and clears cookies
        ok_pw = self.client.post(
            "/api/auth/change-password",
            json={
                "current_password": "ErinPass123!",
                "new_password": "BetterPass99!",
                "confirm_password": "BetterPass99!",
            },
            headers=self._csrf_headers(),
        )
        self.assertEqual(ok_pw.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_admin_rbac_disabled_account_and_audit_log(self) -> None:
        # Unauthenticated admin call rejected
        self.assertEqual(self.client.get("/api/admin/users").status_code, 401)

        # Create regular user + admin user (promoted directly in DB like CLI bootstrap)
        self._register_and_verify("user@example.org", "UserPass123!")
        self._register_and_verify("admin@example.org", "AdminPass123!")
        admin_doc = next(d for d in self.fake_db[COLLECTION_USERS].docs if d["email"] == "admin@example.org")
        user_doc = next(d for d in self.fake_db[COLLECTION_USERS].docs if d["email"] == "user@example.org")
        admin_doc["role"] = "admin"

        # Regular user forbidden on admin endpoints
        user_client = TestClient(app, base_url="http://localhost:5173")
        user_client.post("/api/auth/login", json={"email": "user@example.org", "password": "UserPass123!"})
        self.assertEqual(user_client.get("/api/admin/users").status_code, 403)
        self.assertEqual(user_client.get("/api/admin/activity").status_code, 403)

        # Admin can list users and disable regular user
        admin_client = TestClient(app, base_url="http://localhost:5173")
        admin_client.post("/api/auth/login", json={"email": "admin@example.org", "password": "AdminPass123!"})
        listed = admin_client.get("/api/admin/users")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json()), 2)

        # Admin cannot disable self
        self_disable = admin_client.patch(
            f"/api/admin/users/{admin_doc['_id']}/status",
            json={"is_active": False},
            headers=self._csrf_headers(admin_client),
        )
        self.assertEqual(self_disable.status_code, 400)

        # Disable regular user -> audit log written + active user session blocked immediately
        disable = admin_client.patch(
            f"/api/admin/users/{user_doc['_id']}/status",
            json={"is_active": False},
            headers=self._csrf_headers(admin_client),
        )
        self.assertEqual(disable.status_code, 200)
        self.assertEqual(user_client.get("/api/auth/me").status_code, 403)

        activity = admin_client.get("/api/admin/activity")
        self.assertEqual(activity.status_code, 200)
        self.assertEqual(activity.json()[0]["action"], "user.status.updated")

    def test_csrf_and_origin_protection(self) -> None:
        self._register_and_verify("csrf@example.org", "CsrfPass123!")
        self.client.post("/api/auth/login", json={"email": "csrf@example.org", "password": "CsrfPass123!"})

        # Missing CSRF header on state-changing cookie request rejected
        no_csrf = self.client.patch(
            "/api/auth/me",
            json={"full_name": "Blocked"},
            headers={"Origin": "http://localhost:5173"},
        )
        self.assertEqual(no_csrf.status_code, 403)

        # Disallowed origin rejected
        bad_origin = self.client.patch(
            "/api/auth/me",
            json={"full_name": "Blocked"},
            headers={CSRF_HEADER_NAME: self.client.cookies.get(CSRF_COOKIE_NAME), "Origin": "https://evil.example"},
        )
        self.assertEqual(bad_origin.status_code, 403)

    def test_rate_limiting_triggers_429(self) -> None:
        for _ in range(8):
            r = self.client.post(
                "/api/auth/login",
                json={"email": "brute@example.org", "password": "WrongPassword1"},
            )
            self.assertEqual(r.status_code, 401)
        blocked = self.client.post(
            "/api/auth/login",
            json={"email": "brute@example.org", "password": "WrongPassword1"},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("retry-after", {k.lower() for k in blocked.headers.keys()})

    def test_missing_jwt_secret_returns_503_without_breaking_health(self) -> None:
        with patch.dict(os.environ, {"JWT_SECRET_KEY": ""}, clear=False):
            status_res = self.client.get("/api/auth/status")
            self.assertEqual(status_res.status_code, 200)
            self.assertFalse(status_res.json()["auth_configured"])
            login_res = self.client.post("/api/auth/login", json={"email": "a@b.co", "password": "x"})
            self.assertEqual(login_res.status_code, 503)


if __name__ == "__main__":
    unittest.main()
