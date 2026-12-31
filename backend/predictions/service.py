"""Business logic for prediction persistence, image retention, history, and deletion readiness."""

from __future__ import annotations

import logging
import time
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status
from fastapi.concurrency import run_in_threadpool
from PIL import Image

from backend.db.schemas import DISEASE_CODES
from backend.explainability_service import ExplainabilityService
from backend.inference_service import get_inference_service

from .repository import MODEL_VERSION, PredictionRepository, serialize_prediction
from .storage import GridFSImageStorage

logger = logging.getLogger("leafsight.predictions.service")

_ALLOWED_IDEMPOTENCY_LEN = 128


def _validate_prediction_id(raw_id: str) -> str:
    cleaned = (raw_id or "").strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid prediction ID.",
        )
    try:
        ObjectId(cleaned)
    except (InvalidId, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid prediction ID format.",
        )
    return cleaned


class PredictionPersistenceService:
    """Handles authenticated prediction persistence, privacy-aware GridFS storage, and cleanup."""

    def __init__(
        self,
        *,
        repo: PredictionRepository | None = None,
        storage: GridFSImageStorage | None = None,
    ) -> None:
        self.repo = repo or PredictionRepository()
        self.storage = storage or GridFSImageStorage()

    async def persist_prediction_from_image(
        self,
        *,
        user_doc: dict[str, Any],
        image: Image.Image,
        raw_bytes: bytes,
        content_type: str,
        original_filename: str | None,
        source_type: str = "upload",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        user_id = user_doc["_id"]
        store_images = bool(user_doc.get("store_images", False))
        clean_idem = (idempotency_key or "").strip()[:_ALLOWED_IDEMPOTENCY_LEN] or None

        # Short-circuit retries before invoking GPU inference again.
        if clean_idem:
            existing = await self.repo.find_by_idempotency_key(
                user_id=user_id,
                idempotency_key=clean_idem,
            )
            if existing is not None:
                serialized = serialize_prediction(existing)
                return {
                    "record": serialized,
                    "prediction": serialized["predicted_class"],
                    "confidence": serialized["confidence"],
                    "probabilities": serialized["probabilities"],
                    "heatmap_base64": None,
                    "pure_heatmap_base64": None,
                    "description": serialized.get("description"),
                    "deduplicated": True,
                    "persistence_warning": None,
                }

        # Execute existing untouched ViT-B/16 -> GRU + attention rollout pipeline.
        service = await run_in_threadpool(get_inference_service)
        if service.model is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model is currently unavailable.",
            )

        t0 = time.perf_counter()
        result = await run_in_threadpool(ExplainabilityService.explain, image)
        latency_ms = (time.perf_counter() - t0) * 1000.0
        width, height = image.size

        initial_status = "pending" if store_images else "not_retained"
        try:
            doc, is_dup = await self.repo.insert_prediction(
                user_id=user_id,
                predicted_class=result["prediction"],
                confidence=result["confidence"],
                probabilities=result["probabilities"],
                source_type="sample" if source_type == "sample" else "upload",
                original_filename=original_filename,
                image_width=width,
                image_height=height,
                inference_device=str(service.device),
                latency_ms=latency_ms,
                image_storage_status=initial_status,
                idempotency_key=clean_idem,
                explainability_available=bool(result.get("heatmap_base64")),
                description=result.get("description"),
                model_version=MODEL_VERSION,
            )
        except Exception as exc:
            logger.error("Failed to persist prediction metadata (%s).", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Inference succeeded, but saving the prediction record failed.",
            ) from exc

        if is_dup:
            serialized = serialize_prediction(doc)
            return {
                "record": serialized,
                "prediction": result["prediction"],
                "confidence": result["confidence"],
                "probabilities": result["probabilities"],
                "heatmap_base64": result.get("heatmap_base64"),
                "pure_heatmap_base64": result.get("pure_heatmap_base64"),
                "description": result.get("description"),
                "deduplicated": True,
                "persistence_warning": None,
            }

        persistence_warning: str | None = None
        if store_images:
            uploaded_file_id: Any = None
            try:
                uploaded_file_id, _ = await self.storage.upload_image(
                    data=raw_bytes,
                    content_type=content_type,
                    user_id=str(user_id),
                    prediction_id=str(doc["_id"]),
                    image_role="original",
                )
                await self.repo.insert_image_metadata(
                    prediction_id=doc["_id"],
                    user_id=user_id,
                    storage_path=str(uploaded_file_id),
                    content_type=content_type,
                    size_bytes=len(raw_bytes),
                    image_role="original",
                )
                updated = await self.repo.update_image_state(
                    prediction_id=doc["_id"],
                    user_id=user_id,
                    image_stored=True,
                    image_storage_status="stored",
                    image_id=uploaded_file_id,
                )
                if updated is not None:
                    doc = updated
            except Exception as exc:
                logger.error("Image retention failed for prediction %s (%s).", doc["_id"], type(exc).__name__)
                if uploaded_file_id is not None:
                    await self.storage.delete_image(uploaded_file_id)
                updated = await self.repo.update_image_state(
                    prediction_id=doc["_id"],
                    user_id=user_id,
                    image_stored=False,
                    image_storage_status="failed",
                    image_id=None,
                )
                if updated is not None:
                    doc = updated
                persistence_warning = (
                    "Prediction record was saved, but retaining the original uploaded image failed."
                )

        serialized = serialize_prediction(doc)
        return {
            "record": serialized,
            "prediction": result["prediction"],
            "confidence": result["confidence"],
            "probabilities": result["probabilities"],
            "heatmap_base64": result.get("heatmap_base64"),
            "pure_heatmap_base64": result.get("pure_heatmap_base64"),
            "description": result.get("description"),
            "deduplicated": False,
            "persistence_warning": persistence_warning,
        }

    async def list_predictions(
        self,
        *,
        user_id: Any,
        page: int = 1,
        page_size: int = 12,
        predicted_class: str | None = None,
        search: str | None = None,
        sort: str = "newest",
    ) -> dict[str, Any]:
        if predicted_class and predicted_class != "ALL" and predicted_class not in DISEASE_CODES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid disease class filter.",
            )
        cls_filter = None if not predicted_class or predicted_class == "ALL" else predicted_class
        if sort not in {"newest", "oldest", "confidence_desc", "confidence_asc"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid sort parameter.",
            )
        return await self.repo.list_user_predictions(
            user_id=user_id,
            page=page,
            page_size=page_size,
            predicted_class=cls_filter,
            search=search,
            sort=sort,
        )

    async def get_prediction(self, *, user_id: Any, prediction_id: str) -> dict[str, Any]:
        pid = _validate_prediction_id(prediction_id)
        doc = await self.repo.find_user_prediction(user_id=user_id, prediction_id=pid)
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Prediction record not found.",
            )
        return serialize_prediction(doc)

    async def update_notes(
        self,
        *,
        user_id: Any,
        prediction_id: str,
        user_notes: str | None,
    ) -> dict[str, Any]:
        pid = _validate_prediction_id(prediction_id)
        cleaned = user_notes.strip() if isinstance(user_notes, str) else None
        updated = await self.repo.update_user_prediction_notes(
            user_id=user_id,
            prediction_id=pid,
            user_notes=cleaned or None,
        )
        if updated is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Prediction record not found.",
            )
        return serialize_prediction(updated)

    async def get_prediction_image(self, *, user_id: Any, prediction_id: str) -> tuple[bytes, str]:
        pid = _validate_prediction_id(prediction_id)
        doc = await self.repo.find_user_prediction(user_id=user_id, prediction_id=pid)
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Prediction record not found.",
            )
        if not doc.get("image_stored"):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Original image was not retained for this prediction.",
            )

        image_docs = await self.repo.find_prediction_images(user_id=user_id, prediction_id=pid)
        original = next((i for i in image_docs if i.get("image_role") == "original"), None)
        if original is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored image reference not found.",
            )

        try:
            content = await self.storage.download_image(
                original["storage_path"],
                expected_user_id=str(user_id),
            )
        except PermissionError:
            logger.warning("Blocked mismatched GridFS image ownership for prediction %s.", pid)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Prediction record not found.",
            )
        except Exception as exc:
            logger.error("Failed to retrieve GridFS image for prediction %s (%s).", pid, type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored image could not be retrieved.",
            ) from exc

        return content, original.get("content_type", "application/octet-stream")

    async def get_stats(self, *, user_id: Any) -> dict[str, Any]:
        return await self.repo.get_user_stats(user_id=user_id)

    async def delete_prediction(self, *, user_id: Any, prediction_id: str) -> dict[str, Any]:
        """Delete a prediction and all associated GridFS image objects safely."""
        pid = _validate_prediction_id(prediction_id)
        doc = await self.repo.find_user_prediction(user_id=user_id, prediction_id=pid)
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Prediction record not found.",
            )

        image_docs = await self.repo.find_prediction_images(user_id=user_id, prediction_id=pid)
        images_deleted = 0
        partial_failure = False

        for img_doc in image_docs:
            ok = await self.storage.delete_image(img_doc["storage_path"])
            if not ok:
                partial_failure = True
                continue
            await self.repo.delete_image_metadata(image_doc_id=img_doc["_id"], user_id=user_id)
            images_deleted += 1

        if partial_failure:
            # Keep parent record intact so retry can finish cleaning up remaining GridFS object.
            return {
                "deleted": False,
                "prediction_id": pid,
                "images_deleted": images_deleted,
                "partial_failure": True,
                "message": "Partial failure while deleting stored image data. Retry deletion to complete cleanup.",
            }

        deleted_count = await self.repo.delete_user_prediction_doc(user_id=user_id, prediction_id=pid)
        return {
            "deleted": deleted_count > 0,
            "prediction_id": pid,
            "images_deleted": images_deleted,
            "partial_failure": False,
            "message": "Prediction record and associated image data deleted.",
        }

    async def delete_all_user_predictions_and_images(self, *, user_id: Any) -> dict[str, Any]:
        """
        Reusable account-deletion-ready cleanup service.
        Deletes all prediction records and GridFS images strictly owned by user_id.
        Safe to retry if a partial failure occurs.
        """
        pred_ids = await self.repo.list_all_user_prediction_ids(user_id=user_id)
        predictions_deleted = 0
        images_deleted = 0
        failed_items = 0

        for pid in pred_ids:
            try:
                res = await self.delete_prediction(user_id=user_id, prediction_id=pid)
                if res["partial_failure"]:
                    failed_items += 1
                elif res["deleted"]:
                    predictions_deleted += 1
                images_deleted += res["images_deleted"]
            except HTTPException as exc:
                if exc.status_code == status.HTTP_404_NOT_FOUND:
                    continue
                failed_items += 1
            except Exception as exc:
                logger.error("Cleanup error for prediction %s (%s).", pid, type(exc).__name__)
                failed_items += 1

        # Sweep any orphaned image metadata rows belonging solely to this user.
        remaining_images = await self.repo.find_all_user_images(user_id=user_id)
        for img_doc in remaining_images:
            ok = await self.storage.delete_image(img_doc["storage_path"])
            if ok:
                await self.repo.delete_image_metadata(image_doc_id=img_doc["_id"], user_id=user_id)
                images_deleted += 1
            else:
                failed_items += 1

        partial = failed_items > 0
        return {
            "predictions_deleted": predictions_deleted,
            "images_deleted": images_deleted,
            "failed_items": failed_items,
            "partial_failure": partial,
            "message": (
                "Some records could not be fully cleaned up. Please retry."
                if partial
                else "All user prediction records and stored images deleted."
            ),
        }
