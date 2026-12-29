"""FastAPI routers for /api/analytics/* (user-scoped) and /api/admin/analytics/* (admin-only)."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from backend.auth.dependencies import get_current_user, require_admin
from backend.db.client import get_db

from .exports import build_analytics_csv, build_analytics_pdf
from .repository import AnalyticsRepository
from .schemas import AdminAnalyticsResponse, UserAnalyticsResponse
from .service import AnalyticsService

analytics_router = APIRouter(prefix="/api/analytics", tags=["Analytics"])
admin_analytics_router = APIRouter(prefix="/api/admin/analytics", tags=["Admin Analytics"])


def get_analytics_service() -> AnalyticsService:
    try:
        db = get_db()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not connected. Configure MONGODB_URI to enable analytics.",
        ) from exc
    return AnalyticsService(repo=AnalyticsRepository(db))


# ---------------------------------------------------------------------------
# Authenticated user-scoped analytics
# ---------------------------------------------------------------------------

@analytics_router.get("", response_model=UserAnalyticsResponse)
async def get_user_analytics(
    range_preset: str = Query("30d"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    granularity: Optional[str] = Query(None),
    predicted_class: Optional[str] = Query(None),
    current_user: dict[str, Any] = Depends(get_current_user),
    service: AnalyticsService = Depends(get_analytics_service),
) -> UserAnalyticsResponse:
    data = await service.get_user_analytics(
        user_id=current_user["_id"],
        preset=range_preset,
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
        predicted_class=predicted_class,
    )
    return UserAnalyticsResponse(**data)


@analytics_router.get("/export/csv")
async def export_user_analytics_csv(
    range_preset: str = Query("30d"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    granularity: Optional[str] = Query(None),
    predicted_class: Optional[str] = Query(None),
    current_user: dict[str, Any] = Depends(get_current_user),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Response:
    data = await service.get_user_analytics(
        user_id=current_user["_id"],
        preset=range_preset,
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
        predicted_class=predicted_class,
    )
    csv_bytes = build_analytics_csv(analytics=data, scope_label="Personal Prediction Analytics")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="leafsight-analytics-{data["range"]["preset"]}.csv"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@analytics_router.get("/export/pdf")
async def export_user_analytics_pdf(
    range_preset: str = Query("30d"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    granularity: Optional[str] = Query(None),
    predicted_class: Optional[str] = Query(None),
    current_user: dict[str, Any] = Depends(get_current_user),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Response:
    data = await service.get_user_analytics(
        user_id=current_user["_id"],
        preset=range_preset,
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
        predicted_class=predicted_class,
    )
    pdf_bytes = build_analytics_pdf(analytics=data, scope_label="Personal Prediction Analytics")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="leafsight-analytics-{data["range"]["preset"]}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


# ---------------------------------------------------------------------------
# Administrator platform-wide aggregate analytics
# ---------------------------------------------------------------------------

@admin_analytics_router.get("", response_model=AdminAnalyticsResponse)
async def get_admin_analytics(
    range_preset: str = Query("30d"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    granularity: Optional[str] = Query(None),
    _: dict[str, Any] = Depends(require_admin),
    service: AnalyticsService = Depends(get_analytics_service),
) -> AdminAnalyticsResponse:
    data = await service.get_admin_analytics(
        preset=range_preset,
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
    )
    return AdminAnalyticsResponse(**data)


@admin_analytics_router.get("/export/csv")
async def export_admin_analytics_csv(
    range_preset: str = Query("30d"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    granularity: Optional[str] = Query(None),
    _: dict[str, Any] = Depends(require_admin),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Response:
    data = await service.get_admin_analytics(
        preset=range_preset,
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
    )
    csv_bytes = build_analytics_csv(analytics=data, scope_label="Platform Aggregate Analytics (Admin)")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="leafsight-admin-analytics-{data["range"]["preset"]}.csv"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@admin_analytics_router.get("/export/pdf")
async def export_admin_analytics_pdf(
    range_preset: str = Query("30d"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    granularity: Optional[str] = Query(None),
    _: dict[str, Any] = Depends(require_admin),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Response:
    data = await service.get_admin_analytics(
        preset=range_preset,
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
    )
    pdf_bytes = build_analytics_pdf(analytics=data, scope_label="Platform Aggregate Analytics (Admin)")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="leafsight-admin-analytics-{data["range"]["preset"]}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
