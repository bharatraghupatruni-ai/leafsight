"""MongoDB aggregation pipelines for user and platform-wide analytics."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.asynchronous.database import AsyncDatabase

from backend.db.client import get_db
from backend.db.schemas import (
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_PREDICTIONS,
    COLLECTION_USERS,
    DISEASE_CODES,
)

CONFIDENCE_BAND_DEFS: tuple[tuple[str, float, float], ...] = (
    ("<50%", 0.0, 0.5),
    ("50-60%", 0.5, 0.6),
    ("60-70%", 0.6, 0.7),
    ("70-80%", 0.7, 0.8),
    ("80-90%", 0.8, 0.9),
    ("90-95%", 0.9, 0.95),
    ("95-100%", 0.95, 1.0001),
)

_GRANULARITY_FORMAT = {
    "daily": "%Y-%m-%d",
    "weekly": "%G-W%V",
    "monthly": "%Y-%m",
}


def to_object_id(raw_id: Any) -> ObjectId | str:
    if isinstance(raw_id, ObjectId):
        return raw_id
    try:
        return ObjectId(str(raw_id))
    except (InvalidId, TypeError):
        return str(raw_id)


def build_date_filter(start_dt: datetime | None, end_dt: datetime | None) -> dict[str, Any]:
    if start_dt is None and end_dt is None:
        return {}
    cond: dict[str, Any] = {}
    if start_dt is not None:
        cond["$gte"] = start_dt
    if end_dt is not None:
        cond["$lt"] = end_dt
    return {"created_at": cond}


def _confidence_band_expr() -> dict[str, Any]:
    """MongoDB $switch expression assigning confidence to a fixed band label."""
    branches = []
    for label, lo, hi in CONFIDENCE_BAND_DEFS:
        branches.append(
            {
                "case": {
                    "$and": [
                        {"$gte": [{"$ifNull": ["$confidence", 0.0]}, lo]},
                        {"$lt": [{"$ifNull": ["$confidence", 0.0]}, hi]},
                    ]
                },
                "then": label,
            }
        )
    return {"$switch": {"branches": branches, "default": "<50%"}}


class AnalyticsRepository:
    """Runs bounded MongoDB aggregation pipelines with zero full-collection Python loads."""

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        self._db = db

    @property
    def db(self) -> AsyncDatabase:
        return self._db if self._db is not None else get_db()

    @property
    def predictions(self):
        return self.db[COLLECTION_PREDICTIONS]

    @property
    def users(self):
        return self.db[COLLECTION_USERS]

    @property
    def admin_activity(self):
        return self.db[COLLECTION_ADMIN_ACTIVITY]

    async def aggregate_prediction_metrics(
        self,
        *,
        match_filter: dict[str, Any],
        granularity: str = "daily",
    ) -> dict[str, Any]:
        """Run a single $facet aggregation returning overview, class breakdown, series, and bands."""
        date_fmt = _GRANULARITY_FORMAT.get(granularity, "%Y-%m-%d")
        pipeline: list[dict[str, Any]] = [
            {"$match": match_filter},
            {
                "$facet": {
                    "overview": [
                        {
                            "$group": {
                                "_id": None,
                                "total": {"$sum": 1},
                                "avg_conf": {"$avg": {"$ifNull": ["$confidence", 0.0]}},
                                "min_conf": {"$min": {"$ifNull": ["$confidence", 0.0]}},
                                "max_conf": {"$max": {"$ifNull": ["$confidence", 0.0]}},
                                "classes": {"$addToSet": "$predicted_class"},
                                "images_retained": {
                                    "$sum": {"$cond": [{"$eq": ["$image_stored", True]}, 1, 0]}
                                },
                            }
                        }
                    ],
                    "by_class": [
                        {
                            "$group": {
                                "_id": "$predicted_class",
                                "count": {"$sum": 1},
                                "avg_conf": {"$avg": {"$ifNull": ["$confidence", 0.0]}},
                                "min_conf": {"$min": {"$ifNull": ["$confidence", 0.0]}},
                                "max_conf": {"$max": {"$ifNull": ["$confidence", 0.0]}},
                            }
                        }
                    ],
                    "timeseries": [
                        {"$match": {"created_at": {"$type": "date"}}},
                        {
                            "$group": {
                                "_id": {
                                    "$dateToString": {
                                        "format": date_fmt,
                                        "date": "$created_at",
                                        "timezone": "UTC",
                                    }
                                },
                                "count": {"$sum": 1},
                            }
                        },
                        {"$sort": {"_id": 1}},
                    ],
                    "confidence_bands": [
                        {
                            "$group": {
                                "_id": _confidence_band_expr(),
                                "count": {"$sum": 1},
                            }
                        }
                    ],
                }
            },
        ]
        cursor = await self.predictions.aggregate(pipeline)
        rows = await cursor.to_list(length=1)
        facet = rows[0] if rows else {}
        return self._normalize_prediction_facet(facet)

    @staticmethod
    def _normalize_prediction_facet(facet: dict[str, Any]) -> dict[str, Any]:
        ov_list = facet.get("overview") or []
        ov = ov_list[0] if ov_list else {}
        total = int(ov.get("total", 0))
        images_retained = int(ov.get("images_retained", 0))

        class_map: dict[str, dict[str, Any]] = {}
        for row in facet.get("by_class") or []:
            code = row.get("_id")
            if code in DISEASE_CODES:
                class_map[code] = row

        distribution: list[dict[str, Any]] = []
        most_freq_code: str | None = None
        most_freq_count = 0
        distinct_classes = 0

        for code in DISEASE_CODES:
            row = class_map.get(code)
            cnt = int(row.get("count", 0)) if row else 0
            if cnt > 0:
                distinct_classes += 1
            if cnt > most_freq_count:
                most_freq_count = cnt
                most_freq_code = code
            pct = round((cnt / total) * 100.0, 1) if total > 0 else 0.0
            rel_freq = round((cnt / total), 4) if total > 0 else 0.0
            distribution.append(
                {
                    "code": code,
                    "count": cnt,
                    "percentage": pct,
                    "relative_frequency": rel_freq,
                    "average_confidence": round(float(row.get("avg_conf", 0.0)), 4) if row and cnt > 0 else 0.0,
                    "min_confidence": round(float(row.get("min_conf", 0.0)), 4) if row and cnt > 0 else 0.0,
                    "max_confidence": round(float(row.get("max_conf", 0.0)), 4) if row and cnt > 0 else 0.0,
                }
            )

        series = [
            {"bucket": str(row["_id"]), "count": int(row["count"])}
            for row in (facet.get("timeseries") or [])
            if row.get("_id") is not None
        ]

        band_map = {str(r["_id"]): int(r["count"]) for r in (facet.get("confidence_bands") or [])}
        bands = [
            {"label": label, "count": band_map.get(label, 0)}
            for label, _, _ in CONFIDENCE_BAND_DEFS
        ]

        return {
            "overview": {
                "total_predictions": total,
                "average_confidence": round(float(ov.get("avg_conf", 0.0)), 4) if total > 0 else 0.0,
                "min_confidence": round(float(ov.get("min_conf", 0.0)), 4) if total > 0 else 0.0,
                "max_confidence": round(float(ov.get("max_conf", 0.0)), 4) if total > 0 else 0.0,
                "most_frequent_class": most_freq_code,
                "distinct_classes_detected": distinct_classes,
                "images_retained": images_retained,
                "image_retention_rate": round((images_retained / total) * 100.0, 1) if total > 0 else 0.0,
            },
            "disease_distribution": distribution,
            "activity_series": series,
            "confidence_bands": bands,
        }

    async def count_predictions(self, match_filter: dict[str, Any]) -> int:
        return int(await self.predictions.count_documents(match_filter))

    async def aggregate_admin_users(
        self,
        *,
        start_dt: datetime | None,
        end_dt: datetime | None,
        granularity: str = "daily",
    ) -> dict[str, Any]:
        date_fmt = _GRANULARITY_FORMAT.get(granularity, "%Y-%m-%d")
        reg_match = build_date_filter(start_dt, end_dt)
        reg_match["created_at"] = {**reg_match.get("created_at", {}), "$type": "date"}

        pipeline: list[dict[str, Any]] = [
            {
                "$facet": {
                    "totals": [
                        {
                            "$group": {
                                "_id": None,
                                "total_users": {"$sum": 1},
                                "active_users": {
                                    "$sum": {"$cond": [{"$eq": ["$is_active", True]}, 1, 0]}
                                },
                                "disabled_users": {
                                    "$sum": {"$cond": [{"$eq": ["$is_active", False]}, 1, 0]}
                                },
                                "verified_users": {
                                    "$sum": {"$cond": [{"$eq": ["$email_verified", True]}, 1, 0]}
                                },
                            }
                        }
                    ],
                    "registrations": [
                        {"$match": reg_match},
                        {
                            "$group": {
                                "_id": {
                                    "$dateToString": {
                                        "format": date_fmt,
                                        "date": "$created_at",
                                        "timezone": "UTC",
                                    }
                                },
                                "count": {"$sum": 1},
                            }
                        },
                        {"$sort": {"_id": 1}},
                    ],
                }
            }
        ]
        cursor = await self.users.aggregate(pipeline)
        rows = await cursor.to_list(length=1)
        facet = rows[0] if rows else {}
        tot = (facet.get("totals") or [{}])[0]
        series = [
            {"bucket": str(r["_id"]), "count": int(r["count"])}
            for r in (facet.get("registrations") or [])
            if r.get("_id") is not None
        ]
        new_in_period = sum(item["count"] for item in series)
        return {
            "users": {
                "total_users": int(tot.get("total_users", 0)),
                "active_users": int(tot.get("active_users", 0)),
                "disabled_users": int(tot.get("disabled_users", 0)),
                "verified_users": int(tot.get("verified_users", 0)),
                "new_in_period": new_in_period,
            },
            "registrations_series": series,
        }

    async def aggregate_admin_activity_summary(
        self,
        *,
        start_dt: datetime | None,
        end_dt: datetime | None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        match = build_date_filter(start_dt, end_dt)
        pipeline: list[dict[str, Any]] = [
            {"$match": match},
            {
                "$group": {
                    "_id": "$action",
                    "count": {"$sum": 1},
                    "last_occurred_at": {"$max": "$created_at"},
                }
            },
            {"$sort": {"count": -1, "last_occurred_at": -1}},
            {"$limit": min(max(1, limit), 50)},
        ]
        cursor = await self.admin_activity.aggregate(pipeline)
        rows = await cursor.to_list(length=limit)
        out = []
        for r in rows:
            ts = r.get("last_occurred_at")
            out.append(
                {
                    "action": str(r.get("_id") or "unknown"),
                    "count": int(r.get("count", 0)),
                    "last_occurred_at": ts.isoformat() if isinstance(ts, datetime) else None,
                }
            )
        return out
