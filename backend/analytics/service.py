"""Analytics service producing factual user insights, comparisons, and admin aggregates."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from fastapi.concurrency import run_in_threadpool

from backend.db.client import check_db_health
from backend.db.schemas import DISEASE_CODES
from backend.inference_service import get_inference_service

from .dates import resolve_date_range
from .repository import AnalyticsRepository, build_date_filter, to_object_id

ANALYTICS_DISCLAIMER = (
    "Model-prediction analytics reflect outputs recorded by the ViT-B/16 → GRU classifier. "
    "Confidence scores are not diagnostic accuracy guarantees, and counts do not represent "
    "confirmed agricultural disease prevalence."
)


def _generate_factual_insights(
    *,
    overview: dict[str, Any],
    distribution: list[dict[str, Any]],
    comparison: dict[str, Any],
    period_label: str,
) -> list[str]:
    total = overview["total_predictions"]
    if total == 0:
        return [f"No prediction records were found for {period_label}."]

    insights: list[str] = []
    most_freq = overview.get("most_frequent_class")
    if most_freq:
        entry = next((d for d in distribution if d["code"] == most_freq), None)
        if entry:
            insights.append(
                f"{most_freq} is your most frequently predicted class in {period_label} "
                f"({entry['count']} prediction{'s' if entry['count'] != 1 else ''}, {entry['percentage']:.1f}% of recorded outputs)."
            )

    if overview["distinct_classes_detected"] < len(DISEASE_CODES):
        missing = [d["code"] for d in distribution if d["count"] == 0]
        insights.append(
            f"{overview['distinct_classes_detected']} of 4 classes appear in this period "
            f"(no recorded predictions for: {', '.join(missing)})."
        )
    else:
        insights.append("All 4 supported disease classes appear at least once in this period.")

    if comparison.get("has_previous_window"):
        if comparison.get("has_previous_data"):
            delta = comparison["count_delta"]
            if delta > 0:
                insights.append(f"You recorded {delta} more prediction{'s' if delta != 1 else ''} than the preceding equivalent period.")
            elif delta < 0:
                abs_d = abs(delta)
                insights.append(f"You recorded {abs_d} fewer prediction{'s' if abs_d != 1 else ''} than the preceding equivalent period.")
            else:
                insights.append("Your prediction count matches the preceding equivalent period.")

            # Largest positive class increase
            best_inc = max(comparison["class_deltas"], key=lambda c: c["delta_count"], default=None)
            if best_inc and best_inc["delta_count"] > 0:
                insights.append(
                    f"{best_inc['code']} had the largest increase vs. the previous period "
                    f"(+{best_inc['delta_count']} recorded prediction{'s' if best_inc['delta_count'] != 1 else ''})."
                )
        else:
            insights.append("No prediction records exist in the preceding equivalent period for comparison.")

    insights.append(
        f"Average model confidence in {period_label} is {overview['average_confidence'] * 100:.1f}% "
        f"(range {overview['min_confidence'] * 100:.1f}%–{overview['max_confidence'] * 100:.1f}%). "
        "Confidence reflects softmax probability, not confirmed diagnostic accuracy."
    )
    return insights


class AnalyticsService:
    """Computes strictly scoped user analytics and platform-wide admin aggregates."""

    def __init__(self, repo: AnalyticsRepository | None = None) -> None:
        self.repo = repo or AnalyticsRepository()

    async def get_user_analytics(
        self,
        *,
        user_id: Any,
        preset: str = "30d",
        start_date: str | None = None,
        end_date: str | None = None,
        granularity: str | None = None,
        predicted_class: str | None = None,
    ) -> dict[str, Any]:
        window = resolve_date_range(
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            granularity=granularity,
        )
        cls_filter: str | None = None
        if predicted_class and predicted_class != "ALL":
            if predicted_class not in DISEASE_CODES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid disease class filter.",
                )
            cls_filter = predicted_class

        uid = to_object_id(user_id)
        base_filter: dict[str, Any] = {"user_id": uid}
        if cls_filter:
            base_filter["predicted_class"] = cls_filter

        current_match = {**base_filter, **build_date_filter(window.start_dt, window.end_dt)}
        current = await self.repo.aggregate_prediction_metrics(
            match_filter=current_match,
            granularity=window.granularity,
        )
        total_all_time = await self.repo.count_predictions({"user_id": uid})
        current["overview"]["total_all_time"] = total_all_time

        # Period-over-period comparison
        comparison: dict[str, Any] = {
            "has_previous_window": window.is_bounded,
            "has_previous_data": False,
            "previous_total": 0,
            "count_delta": None,
            "count_change_pct": None,
            "previous_average_confidence": None,
            "confidence_delta": None,
            "class_deltas": [],
        }
        if window.is_bounded and window.prev_start_dt and window.prev_end_dt:
            prev_match = {**base_filter, **build_date_filter(window.prev_start_dt, window.prev_end_dt)}
            prev = await self.repo.aggregate_prediction_metrics(
                match_filter=prev_match,
                granularity=window.granularity,
            )
            prev_total = prev["overview"]["total_predictions"]
            cur_total = current["overview"]["total_predictions"]
            prev_avg = prev["overview"]["average_confidence"]
            cur_avg = current["overview"]["average_confidence"]

            comparison["previous_total"] = prev_total
            comparison["has_previous_data"] = prev_total > 0
            comparison["count_delta"] = cur_total - prev_total
            if prev_total > 0:
                comparison["count_change_pct"] = round(((cur_total - prev_total) / prev_total) * 100.0, 1)
                comparison["previous_average_confidence"] = prev_avg
                comparison["confidence_delta"] = round(cur_avg - prev_avg, 4)

            cur_map = {d["code"]: d["count"] for d in current["disease_distribution"]}
            prev_map = {d["code"]: d["count"] for d in prev["disease_distribution"]}
            comparison["class_deltas"] = [
                {
                    "code": code,
                    "current_count": cur_map.get(code, 0),
                    "previous_count": prev_map.get(code, 0),
                    "delta_count": cur_map.get(code, 0) - prev_map.get(code, 0),
                }
                for code in DISEASE_CODES
            ]

        insights = _generate_factual_insights(
            overview=current["overview"],
            distribution=current["disease_distribution"],
            comparison=comparison,
            period_label=window.label.lower(),
        )

        return {
            "disclaimer": ANALYTICS_DISCLAIMER,
            "range": window.to_metadata(),
            "selected_class": cls_filter,
            "overview": current["overview"],
            "disease_distribution": current["disease_distribution"],
            "activity_series": current["activity_series"],
            "confidence_bands": current["confidence_bands"],
            "period_comparison": comparison,
            "insights": insights,
        }

    async def get_admin_analytics(
        self,
        *,
        preset: str = "30d",
        start_date: str | None = None,
        end_date: str | None = None,
        granularity: str | None = None,
    ) -> dict[str, Any]:
        window = resolve_date_range(
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            granularity=granularity,
        )
        pred_match = build_date_filter(window.start_dt, window.end_dt)
        pred_agg = await self.repo.aggregate_prediction_metrics(
            match_filter=pred_match,
            granularity=window.granularity,
        )
        total_all_time = await self.repo.count_predictions({})
        pred_agg["overview"]["total_all_time"] = total_all_time

        user_agg = await self.repo.aggregate_admin_users(
            start_dt=window.start_dt,
            end_dt=window.end_dt,
            granularity=window.granularity,
        )
        activity_summary = await self.repo.aggregate_admin_activity_summary(
            start_dt=window.start_dt,
            end_dt=window.end_dt,
            limit=10,
        )

        # Operational service health kept separate from prediction analytics
        model_loaded = False
        device = "unknown"
        try:
            inf = get_inference_service()
            model_loaded = inf.model is not None
            device = str(inf.device)
        except Exception:
            model_loaded = False

        try:
            db_health = await check_db_health()
            db_status = "connected" if db_health.get("connected") else db_health.get("status", "disconnected")
        except Exception:
            db_status = "disconnected"

        return {
            "disclaimer": ANALYTICS_DISCLAIMER,
            "range": window.to_metadata(),
            "users": user_agg["users"],
            "registrations_series": user_agg["registrations_series"],
            "predictions": pred_agg["overview"],
            "disease_distribution": pred_agg["disease_distribution"],
            "predictions_series": pred_agg["activity_series"],
            "confidence_bands": pred_agg["confidence_bands"],
            "recent_activity_summary": activity_summary,
            "service_health": {
                "model_loaded": model_loaded,
                "inference_device": device,
                "database_status": db_status,
            },
        }
