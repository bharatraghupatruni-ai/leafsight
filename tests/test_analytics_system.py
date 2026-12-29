"""
Comprehensive offline tests for LEAFSIGHT Phase 5 Analytics & Exports.

Evaluates the actual MongoDB aggregation pipelines produced by AnalyticsRepository
against an in-memory pipeline interpreter so overview, 4-class distribution, UTC
time-series bucketing, confidence bands, period comparisons, admin aggregates,
user isolation, RBAC, CSV formula-injection escaping, and PDF rendering are all
verified end-to-end without live Atlas credentials.
"""

from __future__ import annotations

import copy
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from backend.analytics.dates import resolve_date_range
from backend.analytics.exports import sanitize_csv_cell
from backend.analytics.repository import AnalyticsRepository
from backend.analytics.routes import get_analytics_service
from backend.analytics.service import AnalyticsService
from backend.auth.rate_limit import rate_limiter
from backend.db.schemas import (
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_AUTH_TOKENS,
    COLLECTION_PREDICTIONS,
    COLLECTION_REFRESH_SESSIONS,
    COLLECTION_USERS,
    DISEASE_CODES,
)
from backend.main import app


# ---------------------------------------------------------------------------
# Minimal MongoDB Aggregation Pipeline Evaluator (supports our exact stages)
# ---------------------------------------------------------------------------

def _eval_match(doc: dict, cond: dict) -> bool:
    for key, expected in cond.items():
        val = doc.get(key)
        if isinstance(expected, dict):
            for op, arg in expected.items():
                if op == "$gte":
                    if val is None or not (val >= arg):
                        return False
                elif op == "$gt":
                    if val is None or not (val > arg):
                        return False
                elif op == "$lt":
                    if val is None or not (val < arg):
                        return False
                elif op == "$type":
                    if arg == "date" and not isinstance(val, datetime):
                        return False
                else:
                    raise NotImplementedError(f"Unsupported $match op {op}")
        else:
            if val != expected:
                return False
    return True


def _eval_expr(doc: dict, expr):
    if isinstance(expr, str) and expr.startswith("$"):
        return doc.get(expr[1:])
    if isinstance(expr, dict):
        if "$ifNull" in expr:
            a, default = expr["$ifNull"]
            v = _eval_expr(doc, a)
            return default if v is None else v
        if "$eq" in expr:
            a, b = expr["$eq"]
            return _eval_expr(doc, a) == _eval_expr(doc, b)
        if "$gte" in expr:
            a, b = expr["$gte"]
            return _eval_expr(doc, a) >= _eval_expr(doc, b)
        if "$lt" in expr:
            a, b = expr["$lt"]
            return _eval_expr(doc, a) < _eval_expr(doc, b)
        if "$and" in expr:
            return all(_eval_expr(doc, sub) for sub in expr["$and"])
        if "$cond" in expr:
            cond_e, t_val, f_val = expr["$cond"]
            return _eval_expr(doc, t_val) if _eval_expr(doc, cond_e) else _eval_expr(doc, f_val)
        if "$switch" in expr:
            for br in expr["$switch"]["branches"]:
                if _eval_expr(doc, br["case"]):
                    return _eval_expr(doc, br["then"])
            return _eval_expr(doc, expr["$switch"].get("default"))
        if "$dateToString" in expr:
            cfg = expr["$dateToString"]
            dt = _eval_expr(doc, cfg["date"])
            if not isinstance(dt, datetime):
                return None
            dt_utc = dt.astimezone(timezone.utc)
            fmt = cfg["format"]
            if fmt == "%G-W%V":
                iso = dt_utc.isocalendar()
                return f"{iso.year}-W{iso.week:02d}"
            return dt_utc.strftime(fmt)
    return expr


def _run_pipeline(docs: list[dict], pipeline: list[dict]) -> list[dict]:
    cur = [copy.deepcopy(d) for d in docs]
    for stage in pipeline:
        if "$match" in stage:
            cur = [d for d in cur if _eval_match(d, stage["$match"])]
        elif "$facet" in stage:
            return [{name: _run_pipeline(cur, sub_p) for name, sub_p in stage["$facet"].items()}]
        elif "$group" in stage:
            spec = stage["$group"]
            groups: dict = {}
            for d in cur:
                gk = _eval_expr(d, spec["_id"])
                groups.setdefault(gk, []).append(d)
            out = []
            for gk, items in groups.items():
                row = {"_id": gk}
                for field, acc in spec.items():
                    if field == "_id":
                        continue
                    if "$sum" in acc:
                        row[field] = sum(_eval_expr(it, acc["$sum"]) for it in items)
                    elif "$avg" in acc:
                        vals = [_eval_expr(it, acc["$avg"]) for it in items]
                        row[field] = sum(vals) / len(vals) if vals else 0.0
                    elif "$min" in acc:
                        vals = [_eval_expr(it, acc["$min"]) for it in items]
                        row[field] = min(vals) if vals else None
                    elif "$max" in acc:
                        vals = [_eval_expr(it, acc["$max"]) for it in items]
                        row[field] = max(vals) if vals else None
                    elif "$addToSet" in acc:
                        row[field] = list({_eval_expr(it, acc["$addToSet"]) for it in items})
                out.append(row)
            cur = out
        elif "$sort" in stage:
            for field, direction in reversed(list(stage["$sort"].items())):
                cur.sort(
                    key=lambda d: (d.get(field) is None, d.get(field)),
                    reverse=direction < 0,
                )
        elif "$limit" in stage:
            cur = cur[: stage["$limit"]]
        else:
            raise NotImplementedError(f"Unsupported stage {stage}")
    return cur


class _FakeAggCursor:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows

    async def to_list(self, length: int | None = None):
        return self._rows if length is None else self._rows[:length]


class _FakeCollection:
    def __init__(self, unique_fields: tuple[str, ...] = ()) -> None:
        self.docs: list[dict] = []
        self.unique_fields = unique_fields

    async def insert_one(self, doc: dict):
        for f in self.unique_fields:
            if f in doc and any(d.get(f) == doc[f] for d in self.docs):
                raise DuplicateKeyError(f"Duplicate {f}")
        stored = copy.deepcopy(doc)
        if "_id" not in stored:
            stored["_id"] = ObjectId()
        self.docs.append(stored)
        return type("Res", (), {"inserted_id": stored["_id"]})()

    async def find_one(self, query: dict, projection=None):
        for d in self.docs:
            if _eval_match(d, query):
                return copy.deepcopy(d)
        return None

    async def find_one_and_update(self, query: dict, update: dict, return_document=ReturnDocument.BEFORE):
        for d in self.docs:
            if _eval_match(d, query):
                before = copy.deepcopy(d)
                for k, v in update.get("$set", {}).items():
                    d[k] = copy.deepcopy(v)
                return copy.deepcopy(d) if return_document == ReturnDocument.AFTER else before
        return None

    async def update_many(self, query: dict, update: dict):
        c = 0
        for d in self.docs:
            if _eval_match(d, query):
                for k, v in update.get("$set", {}).items():
                    d[k] = copy.deepcopy(v)
                c += 1
        return type("Res", (), {"modified_count": c})()

    async def count_documents(self, query: dict) -> int:
        return sum(1 for d in self.docs if _eval_match(d, query))

    async def aggregate(self, pipeline: list[dict]):
        return _FakeAggCursor(_run_pipeline(self.docs, pipeline))


class _FakeDB:
    def __init__(self) -> None:
        self.cols = {
            COLLECTION_USERS: _FakeCollection(unique_fields=("email",)),
            COLLECTION_REFRESH_SESSIONS: _FakeCollection(unique_fields=("token_hash",)),
            COLLECTION_AUTH_TOKENS: _FakeCollection(unique_fields=("token_hash",)),
            COLLECTION_PREDICTIONS: _FakeCollection(),
            COLLECTION_ADMIN_ACTIVITY: _FakeCollection(),
        }

    def __getitem__(self, name: str):
        return self.cols[name]


TEST_ENV = {
    "APP_ENV": "development",
    "JWT_SECRET_KEY": "C" * 48,
    "DEV_AUTH_ECHO_TOKENS": "true",
    "SMTP_HOST": "",
    "CORS_ORIGINS": "http://localhost:5173,http://127.0.0.1:5173",
    "AUTH_COOKIE_SECURE": "false",
}


class TestAnalyticsSystem(unittest.TestCase):
    def setUp(self) -> None:
        rate_limiter.reset()
        self.db = _FakeDB()
        self.env_patch = patch.dict(os.environ, TEST_ENV, clear=False)
        self.auth_db_patch = patch("backend.auth.dependencies.get_db", return_value=self.db)
        self.health_patch = patch("backend.analytics.service.check_db_health", new=AsyncMock(return_value={"status": "ok", "connected": True}))
        self.inf_patch = patch("backend.analytics.service.get_inference_service", return_value=MagicMock(model=object(), device="cpu"))

        self.env_patch.start()
        self.auth_db_patch.start()
        self.health_patch.start()
        self.inf_patch.start()
        app.dependency_overrides[get_analytics_service] = lambda: AnalyticsService(repo=AnalyticsRepository(self.db))

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.inf_patch.stop()
        self.health_patch.stop()
        self.auth_db_patch.stop()
        self.env_patch.stop()
        rate_limiter.reset()

    def _signup_login(self, email: str, *, role: str = "user") -> tuple[TestClient, dict]:
        c = TestClient(app, base_url="http://localhost:5173")
        reg = c.post("/api/auth/register", json={"full_name": email.split("@")[0].title(), "email": email, "password": "Password123!"})
        tok = reg.json()["dev_token"]
        c.post("/api/auth/verify-email", json={"token": tok})
        if role == "admin":
            doc = next(d for d in self.db[COLLECTION_USERS].docs if d["email"] == email)
            doc["role"] = "admin"
        login = c.post("/api/auth/login", json={"email": email, "password": "Password123!"})
        return c, login.json()["user"]

    def _seed_pred(self, user_id: str, cls: str, conf: float, days_ago: int, *, stored: bool = False):
        ts = datetime.now(timezone.utc) - timedelta(days=days_ago)
        self.db[COLLECTION_PREDICTIONS].docs.append(
            {
                "_id": ObjectId(),
                "user_id": ObjectId(user_id),
                "predicted_class": cls,
                "confidence": conf,
                "probabilities": {k: (conf if k == cls else 0.0) for k in DISEASE_CODES},
                "source_type": "upload",
                "model_version": "vit-gru-v1",
                "image_stored": stored,
                "created_at": ts,
            }
        )

    def test_date_range_validation_and_csv_sanitization(self) -> None:
        self.assertEqual(sanitize_csv_cell("=CMD|' /C calc'!A0"), "'=CMD|' /C calc'!A0")
        self.assertEqual(sanitize_csv_cell("+1+1"), "'+1+1")
        self.assertEqual(sanitize_csv_cell("-2"), "'-2")
        self.assertEqual(sanitize_csv_cell("@SUM(A1)"), "'@SUM(A1)")
        self.assertEqual(sanitize_csv_cell("Blast"), "Blast")

        win = resolve_date_range(preset="7d")
        self.assertTrue(win.is_bounded)
        self.assertEqual((win.end_dt - win.start_dt).days, 7)

        all_win = resolve_date_range(preset="all")
        self.assertFalse(all_win.is_bounded)

        with self.assertRaises(Exception):
            resolve_date_range(preset="custom", start_date="2026-12-20", end_date="2026-12-10")
        with self.assertRaises(Exception):
            resolve_date_range(preset="invalid")

    def test_user_analytics_isolation_empty_comparison_and_buckets(self) -> None:
        user_a, ua_info = self._signup_login("ana@example.org")
        user_b, ub_info = self._signup_login("ben@example.org")

        # Empty dataset handled cleanly with all 4 classes
        empty = user_a.get("/api/analytics?range_preset=30d").json()
        self.assertEqual(empty["overview"]["total_predictions"], 0)
        self.assertEqual(len(empty["disease_distribution"]), 4)
        self.assertFalse(empty["period_comparison"]["has_previous_data"])

        # Seed User A: 3 in current 30d window, 1 in previous 30d window
        self._seed_pred(ua_info["id"], "Bacterialblight", 0.96, 1, stored=True)
        self._seed_pred(ua_info["id"], "Bacterialblight", 0.88, 5, stored=False)
        self._seed_pred(ua_info["id"], "Blast", 0.72, 10, stored=False)
        self._seed_pred(ua_info["id"], "Tungro", 0.65, 40, stored=False)

        # Seed User B: must never leak into User A's analytics
        self._seed_pred(ub_info["id"], "Brownspot", 0.99, 2, stored=True)
        self._seed_pred(ub_info["id"], "Brownspot", 0.99, 3, stored=True)

        data = user_a.get("/api/analytics?range_preset=30d&granularity=daily").json()
        ov = data["overview"]
        self.assertEqual(ov["total_predictions"], 3)
        self.assertEqual(ov["total_all_time"], 4)
        self.assertEqual(ov["most_frequent_class"], "Bacterialblight")
        self.assertEqual(ov["distinct_classes_detected"], 2)
        self.assertEqual(ov["images_retained"], 1)
        self.assertAlmostEqual(ov["average_confidence"], round((0.96 + 0.88 + 0.72) / 3, 4), places=4)

        dist = {d["code"]: d for d in data["disease_distribution"]}
        self.assertEqual(dist["Bacterialblight"]["count"], 2)
        self.assertEqual(dist["Brownspot"]["count"], 0)
        self.assertEqual(dist["Tungro"]["count"], 0)
        self.assertEqual(len(data["activity_series"]), 3)

        # Comparison vs prior 30d window (1 prediction)
        comp = data["period_comparison"]
        self.assertTrue(comp["has_previous_data"])
        self.assertEqual(comp["previous_total"], 1)
        self.assertEqual(comp["count_delta"], 2)

        # Confidence bands sum to total
        self.assertEqual(sum(b["count"] for b in data["confidence_bands"]), 3)

        # Weekly & monthly bucketing
        self.assertTrue(len(user_a.get("/api/analytics?range_preset=all&granularity=monthly").json()["activity_series"]) >= 1)
        self.assertTrue(len(user_a.get("/api/analytics?range_preset=90d&granularity=weekly").json()["activity_series"]) >= 1)

        # Invalid class / date ranges rejected
        self.assertEqual(user_a.get("/api/analytics?predicted_class=Invalid").status_code, 400)
        self.assertEqual(user_a.get("/api/analytics?range_preset=custom&start_date=2026-12-20&end_date=2026-12-01").status_code, 400)

    def test_admin_analytics_rbac_privacy_and_exports(self) -> None:
        user_a, ua_info = self._signup_login("regular@example.org")
        admin_c, admin_info = self._signup_login("boss@example.org", role="admin")
        anon = TestClient(app, base_url="http://localhost:5173")

        # AuthZ enforcement
        self.assertEqual(anon.get("/api/analytics").status_code, 401)
        self.assertEqual(anon.get("/api/admin/analytics").status_code, 401)
        self.assertEqual(user_a.get("/api/admin/analytics").status_code, 403)
        self.assertEqual(user_a.get("/api/admin/analytics/export/csv").status_code, 403)
        self.assertEqual(user_a.get("/api/admin/analytics/export/pdf").status_code, 403)

        # Empty platform works for admin
        empty_admin = admin_c.get("/api/admin/analytics?range_preset=30d").json()
        self.assertEqual(empty_admin["users"]["total_users"], 2)
        self.assertEqual(empty_admin["predictions"]["total_predictions"], 0)

        # Seed predictions & audit log
        self._seed_pred(ua_info["id"], "Tungro", 0.94, 1, stored=True)
        self._seed_pred(admin_info["id"], "Blast", 0.89, 2, stored=False)
        self.db[COLLECTION_ADMIN_ACTIVITY].docs.append(
            {
                "_id": ObjectId(),
                "admin_id": ObjectId(admin_info["id"]),
                "action": "user.status.updated",
                "created_at": datetime.now(timezone.utc),
            }
        )

        adm = admin_c.get("/api/admin/analytics?range_preset=30d").json()
        self.assertEqual(adm["predictions"]["total_predictions"], 2)
        self.assertEqual(adm["predictions"]["images_retained"], 1)
        self.assertEqual(adm["recent_activity_summary"][0]["action"], "user.status.updated")
        self.assertEqual(adm["service_health"]["database_status"], "connected")
        # Ensure zero sensitive user fields leak
        raw_text = str(adm)
        self.assertNotIn("password_hash", raw_text)
        self.assertNotIn("regular@example.org", raw_text)

        # User CSV & PDF exports
        u_csv = user_a.get("/api/analytics/export/csv?range_preset=30d")
        self.assertEqual(u_csv.status_code, 200)
        self.assertIn("text/csv", u_csv.headers["content-type"])
        csv_text = u_csv.content.decode("utf-8")
        self.assertIn("Tungro,1", csv_text)
        self.assertNotIn("Blast,1", csv_text)  # User A isolation inside export!

        u_pdf = user_a.get("/api/analytics/export/pdf?range_preset=30d")
        self.assertEqual(u_pdf.status_code, 200)
        self.assertEqual(u_pdf.headers["content-type"], "application/pdf")
        self.assertTrue(u_pdf.content.startswith(b"%PDF"))

        # Admin CSV & PDF exports
        a_csv = admin_c.get("/api/admin/analytics/export/csv?range_preset=30d")
        self.assertEqual(a_csv.status_code, 200)
        self.assertIn("Platform Aggregate Analytics", a_csv.content.decode("utf-8"))
        self.assertNotIn("regular@example.org", a_csv.content.decode("utf-8"))

        a_pdf = admin_c.get("/api/admin/analytics/export/pdf?range_preset=30d")
        self.assertEqual(a_pdf.status_code, 200)
        self.assertTrue(a_pdf.content.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
