"""FastAPI router for authenticated /api/predictions/* endpoints."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from backend.auth.dependencies import get_current_user, verify_csrf_and_origin
from backend.db.client import get_db

from .repository import PredictionRepository
from .schemas import (
    DeleteHistoryResponse,
    DeletePredictionResponse,
    PredictionCreateResponse,
    PredictionListResponse,
    PredictionRecord,
    PredictionStatsResponse,
    UpdatePredictionNotesRequest,
)
from .service import PredictionPersistenceService
from .storage import GridFSImageStorage

predictions_router = APIRouter(prefix="/api/predictions", tags=["Predictions"])


def get_prediction_service() -> PredictionPersistenceService:
    try:
        db = get_db()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not connected. Configure MONGODB_URI to enable prediction persistence.",
        ) from exc
    return PredictionPersistenceService(
        repo=PredictionRepository(db),
        storage=GridFSImageStorage(),
    )


def _detect_mime_from_format(pil_format: str | None) -> str:
    fmt = (pil_format or "").upper()
    return {
        "JPEG": "image/jpeg",
        "PNG": "image/png",
        "WEBP": "image/webp",
        "BMP": "image/bmp",
    }.get(fmt, "application/octet-stream")


@predictions_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=PredictionCreateResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def create_prediction(
    file: UploadFile = File(...),
    source_type: str = Form("upload"),
    idempotency_key: Optional[str] = Form(None),
    current_user: dict[str, Any] = Depends(get_current_user),
    service: PredictionPersistenceService = Depends(get_prediction_service),
) -> PredictionCreateResponse:
    # Reuse the exact existing validation helpers without duplicating logic or altering limits.
    from backend.main import read_upload_limited, validate_and_open_image

    contents = await read_upload_limited(file)
    image = await run_in_threadpool(validate_and_open_image, file, contents)
    detected_mime = _detect_mime_from_format(image.format)

    result = await service.persist_prediction_from_image(
        user_doc=current_user,
        image=image,
        raw_bytes=contents,
        content_type=detected_mime,
        original_filename=file.filename,
        source_type=source_type,
        idempotency_key=idempotency_key,
    )
    return PredictionCreateResponse(**result)


@predictions_router.get("/stats", response_model=PredictionStatsResponse)
async def get_prediction_stats(
    current_user: dict[str, Any] = Depends(get_current_user),
    service: PredictionPersistenceService = Depends(get_prediction_service),
) -> PredictionStatsResponse:
    stats = await service.get_stats(user_id=current_user["_id"])
    return PredictionStatsResponse(**stats)


@predictions_router.get("", response_model=PredictionListResponse)
async def list_predictions(
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    predicted_class: Optional[str] = Query(None),
    q: Optional[str] = Query(None, max_length=80),
    sort: str = Query("newest"),
    current_user: dict[str, Any] = Depends(get_current_user),
    service: PredictionPersistenceService = Depends(get_prediction_service),
) -> PredictionListResponse:
    data = await service.list_predictions(
        user_id=current_user["_id"],
        page=page,
        page_size=page_size,
        predicted_class=predicted_class,
        search=q,
        sort=sort,
    )
    return PredictionListResponse(**data)


@predictions_router.get("/{prediction_id}", response_model=PredictionRecord)
async def get_prediction_detail(
    prediction_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    service: PredictionPersistenceService = Depends(get_prediction_service),
) -> PredictionRecord:
    rec = await service.get_prediction(user_id=current_user["_id"], prediction_id=prediction_id)
    return PredictionRecord(**rec)


@predictions_router.patch(
    "/{prediction_id}",
    response_model=PredictionRecord,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def update_prediction_notes(
    prediction_id: str,
    payload: UpdatePredictionNotesRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    service: PredictionPersistenceService = Depends(get_prediction_service),
) -> PredictionRecord:
    rec = await service.update_notes(
        user_id=current_user["_id"],
        prediction_id=prediction_id,
        user_notes=payload.user_notes,
    )
    return PredictionRecord(**rec)


@predictions_router.get("/{prediction_id}/image")
async def get_prediction_image(
    prediction_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    service: PredictionPersistenceService = Depends(get_prediction_service),
) -> Response:
    content, media_type = await service.get_prediction_image(
        user_id=current_user["_id"],
        prediction_id=prediction_id,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@predictions_router.delete(
    "/{prediction_id}",
    response_model=DeletePredictionResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def delete_prediction(
    prediction_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    service: PredictionPersistenceService = Depends(get_prediction_service),
) -> DeletePredictionResponse:
    res = await service.delete_prediction(user_id=current_user["_id"], prediction_id=prediction_id)
    return DeletePredictionResponse(**res)


@predictions_router.delete(
    "",
    response_model=DeleteHistoryResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def delete_all_predictions(
    current_user: dict[str, Any] = Depends(get_current_user),
    service: PredictionPersistenceService = Depends(get_prediction_service),
) -> DeleteHistoryResponse:
    res = await service.delete_all_user_predictions_and_images(user_id=current_user["_id"])
    return DeleteHistoryResponse(**res)
