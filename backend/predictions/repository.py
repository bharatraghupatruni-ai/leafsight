"""Async MongoDB repository for predictions and prediction_images (always ownership-scoped)."""

from __future__ import annotations

import math
import re
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from backend.db.client import get_db, utc_now
from backend.db.schemas import (
    COLLECTION_PREDICTION_IMAGES,
    COLLECTION_PREDICTIONS,
    DISEASE_CODES,
    GRIDFS_BUCKET_NAME,
)

MODEL_VERSION = "vit-gru-v1"

_SORT_MAP: dict[str, tuple[str, int]] = {
    "newest": ("created_at", DESCENDING),
    "oldest": ("created_at", ASCENDING),
    "confidence_desc": ("confidence", DESCENDING),
    "confidence_asc": ("confidence", ASCENDING),
}


def to_object_id(raw_id: str | ObjectId) -> ObjectId | str:
    if isinstance(raw_id, ObjectId):
        return raw_id
    try:
        return ObjectId(str(raw_id))
    except (InvalidId, TypeError):
        return str(raw_id)


def sanitize_filename(raw_name: str | None) -> str | None:
    """Strip directory components and control chars from a client-supplied filename."""
    if not raw_name or not isinstance(raw_name, str):
        return None
    base = raw_name.replace("\\", "/").split("/")[-1].strip()
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base)
    return base[:180] or None


def serialize_prediction(doc: dict[str, Any]) -> dict[str, Any]:
    pred_id = str(doc["_id"])
    image_stored = bool(doc.get("image_stored", False))
    return {
        "id": pred_id,
        "predicted_class": doc["predicted_class"],
        "confidence": float(doc["confidence"]),
        "probabilities": {k: float(v) for k, v in (doc.get("probabilities") or {}).items()},
        "image_width": doc.get("image_width"),
        "image_height": doc.get("image_height"),
        "source_type": doc.get("source_type", "upload"),
        "original_filename": doc.get("original_filename"),
        "model_version": doc.get("model_version", MODEL_VERSION),
        "inference_device": doc.get("inference_device"),
        "latency_ms": doc.get("latency_ms"),
        "user_notes": doc.get("user_notes"),
        "image_stored": image_stored,
        "image_storage_status": doc.get("image_storage_status", "stored" if image_stored else "not_retained"),
        "image_url": f"/api/predictions/{pred_id}/image" if image_stored else None,
        "explainability_available": bool(doc.get("explainability_available", False)),
        "description": doc.get("description"),
        "created_at": doc["created_at"],
    }


class PredictionRepository:
    """Ownership-enforced MongoDB data access for prediction records and image metadata."""

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        self._db = db

    @property
    def db(self) -> AsyncDatabase:
        return self._db if self._db is not None else get_db()

    @property
    def predictions(self):
        return self.db[COLLECTION_PREDICTIONS]

    @property
    def images(self):
        return self.db[COLLECTION_PREDICTION_IMAGES]

    async def find_by_idempotency_key(
        self,
        *,
        user_id: str | ObjectId,
        idempotency_key: str,
    ) -> dict[str, Any] | None:
        return await self.predictions.find_one(
            {
                "user_id": to_object_id(user_id),
                "idempotency_key": idempotency_key,
            }
        )

    async def insert_prediction(
        self,
        *,
        user_id: str | ObjectId,
        predicted_class: str,
        confidence: float,
        probabilities: dict[str, float],
        source_type: str,
        original_filename: str | None,
        image_width: int | None,
        image_height: int | None,
        inference_device: str | None,
        latency_ms: float | None,
        image_storage_status: str,
        idempotency_key: str | None,
        explainability_available: bool,
        description: str | None,
        model_version: str = MODEL_VERSION,
    ) -> tuple[dict[str, Any], bool]:
        """
        Insert a prediction document.
        Returns (document, is_duplicate). On DuplicateKeyError for idempotency_key,
        returns the existing record owned by the same user.
        """
        now = utc_now()
        doc: dict[str, Any] = {
            "user_id": to_object_id(user_id),
            "predicted_class": predicted_class,
            "confidence": float(confidence),
            "probabilities": {k: float(v) for k, v in probabilities.items()},
            "image_width": int(image_width) if image_width and image_width > 0 else None,
            "image_height": int(image_height) if image_height and image_height > 0 else None,
            "source_type": source_type if source_type in ("upload", "sample") else "upload",
            "original_filename": sanitize_filename(original_filename),
            "model_version": model_version,
            "inference_device": inference_device,
            "latency_ms": round(float(latency_ms), 2) if latency_ms is not None else None,
            "user_notes": None,
            "image_stored": False,
            "image_storage_status": image_storage_status,
            "image_id": None,
            "idempotency_key": idempotency_key or None,
            "explainability_available": bool(explainability_available),
            "description": description,
            "created_at": now,
        }
        try:
            res = await self.predictions.insert_one(doc)
        except DuplicateKeyError:
            if idempotency_key:
                existing = await self.find_by_idempotency_key(
                    user_id=user_id,
                    idempotency_key=idempotency_key,
                )
                if existing is not None:
                    return existing, True
            raise
        doc["_id"] = res.inserted_id
        return doc, False

    async def update_image_state(
        self,
        *,
        prediction_id: str | ObjectId,
        user_id: str | ObjectId,
        image_stored: bool,
        image_storage_status: str,
        image_id: str | ObjectId | None,
    ) -> dict[str, Any] | None:
        return await self.predictions.find_one_and_update(
            {"_id": to_object_id(prediction_id), "user_id": to_object_id(user_id)},
            {
                "$set": {
                    "image_stored": bool(image_stored),
                    "image_storage_status": image_storage_status,
                    "image_id": image_id,
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    async def insert_image_metadata(
        self,
        *,
        prediction_id: str | ObjectId,
        user_id: str | ObjectId,
        storage_path: str,
        content_type: str,
        size_bytes: int,
        image_role: str = "original",
        storage_provider: str = "mongodb_gridfs",
        bucket_name: str = GRIDFS_BUCKET_NAME,
    ) -> dict[str, Any]:
        doc = {
            "prediction_id": to_object_id(prediction_id),
            "user_id": to_object_id(user_id),
            "storage_provider": storage_provider,
            "bucket_name": bucket_name,
            "storage_path": storage_path,
            "image_role": image_role,
            "content_type": content_type,
            "size_bytes": int(size_bytes),
            "created_at": utc_now(),
        }
        res = await self.images.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def find_user_prediction(
        self,
        *,
        user_id: str | ObjectId,
        prediction_id: str | ObjectId,
    ) -> dict[str, Any] | None:
        return await self.predictions.find_one(
            {
                "_id": to_object_id(prediction_id),
                "user_id": to_object_id(user_id),
            }
        )

    async def find_prediction_images(
        self,
        *,
        user_id: str | ObjectId,
        prediction_id: str | ObjectId,
    ) -> list[dict[str, Any]]:
        cursor = self.images.find(
            {
                "prediction_id": to_object_id(prediction_id),
                "user_id": to_object_id(user_id),
            }
        )
        return await cursor.to_list(length=20)

    async def find_all_user_images(self, *, user_id: str | ObjectId) -> list[dict[str, Any]]:
        cursor = self.images.find({"user_id": to_object_id(user_id)})
        return await cursor.to_list(length=10000)

    async def delete_image_metadata(self, *, image_doc_id: str | ObjectId, user_id: str | ObjectId) -> int:
        res = await self.images.delete_one(
            {"_id": to_object_id(image_doc_id), "user_id": to_object_id(user_id)}
        )
        return int(res.deleted_count)

    async def delete_user_prediction_doc(
        self,
        *,
        user_id: str | ObjectId,
        prediction_id: str | ObjectId,
    ) -> int:
        res = await self.predictions.delete_one(
            {
                "_id": to_object_id(prediction_id),
                "user_id": to_object_id(user_id),
            }
        )
        return int(res.deleted_count)

    async def list_all_user_prediction_ids(self, *, user_id: str | ObjectId) -> list[str]:
        cursor = self.predictions.find({"user_id": to_object_id(user_id)}, {"_id": 1})
        docs = await cursor.to_list(length=10000)
        return [str(d["_id"]) for d in docs]

    async def update_user_prediction_notes(
        self,
        *,
        user_id: str | ObjectId,
        prediction_id: str | ObjectId,
        user_notes: str | None,
    ) -> dict[str, Any] | None:
        return await self.predictions.find_one_and_update(
            {
                "_id": to_object_id(prediction_id),
                "user_id": to_object_id(user_id),
            },
            {"$set": {"user_notes": user_notes}},
            return_document=ReturnDocument.AFTER,
        )

    async def list_user_predictions(
        self,
        *,
        user_id: str | ObjectId,
        page: int = 1,
        page_size: int = 12,
        predicted_class: str | None = None,
        search: str | None = None,
        sort: str = "newest",
    ) -> dict[str, Any]:
        safe_page = max(1, int(page))
        safe_size = min(max(1, int(page_size)), 50)
        query: dict[str, Any] = {"user_id": to_object_id(user_id)}

        if predicted_class and predicted_class in DISEASE_CODES:
            query["predicted_class"] = predicted_class
        if search and search.strip():
            # Escape regex metacharacters to prevent ReDoS or operator injection.
            escaped = re.escape(search.strip()[:80])
            query["original_filename"] = {"$regex": escaped, "$options": "i"}

        sort_field, sort_dir = _SORT_MAP.get(sort, _SORT_MAP["newest"])
        total = await self.predictions.count_documents(query)
        total_pages = max(1, math.ceil(total / safe_size)) if total > 0 else 1

        skip = (safe_page - 1) * safe_size
        cursor = self.predictions.find(query).sort(sort_field, sort_dir).skip(skip).limit(safe_size)
        docs = await cursor.to_list(length=safe_size)
        return {
            "items": [serialize_prediction(d) for d in docs],
            "total": int(total),
            "page": safe_page,
            "page_size": safe_size,
            "total_pages": total_pages,
        }

    async def get_user_stats(self, *, user_id: str | ObjectId) -> dict[str, Any]:
        uid = to_object_id(user_id)
        cursor = self.predictions.find(
            {"user_id": uid},
            {"predicted_class": 1, "confidence": 1, "image_stored": 1},
        )
        docs = await cursor.to_list(length=10000)

        counts = {code: 0 for code in DISEASE_CODES}
        conf_sum = 0.0
        images_retained = 0
        for doc in docs:
            cls = doc.get("predicted_class")
            if cls in counts:
                counts[cls] += 1
            conf_sum += float(doc.get("confidence", 0.0))
            if doc.get("image_stored"):
                images_retained += 1

        total = len(docs)
        most_frequent = max(counts, key=lambda c: counts[c]) if total > 0 else None
        if total > 0 and counts[most_frequent] == 0:
            most_frequent = None

        distribution = [
            {
                "code": code,
                "count": counts[code],
                "percentage": round((counts[code] / total) * 100, 1) if total > 0 else 0.0,
            }
            for code in DISEASE_CODES
        ]
        return {
            "total_predictions": total,
            "images_retained": images_retained,
            "mean_confidence": round(conf_sum / total, 4) if total > 0 else 0.0,
            "most_frequent_class": most_frequent,
            "model_version": MODEL_VERSION,
            "class_distribution": distribution,
        }
