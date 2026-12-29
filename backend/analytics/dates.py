"""Timezone-safe UTC date-range parsing and preceding-period calculations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status

ALLOWED_PRESETS = ("7d", "30d", "90d", "12m", "all", "custom")
ALLOWED_GRANULARITIES = ("daily", "weekly", "monthly")
MAX_CUSTOM_RANGE_DAYS = 3660  # ~10 years safety bound


@dataclass(frozen=True)
class DateRangeWindow:
    preset: str
    granularity: str
    start_dt: datetime | None          # inclusive UTC
    end_dt: datetime | None            # exclusive UTC
    prev_start_dt: datetime | None     # inclusive UTC
    prev_end_dt: datetime | None       # exclusive UTC
    label: str

    @property
    def is_bounded(self) -> bool:
        return self.start_dt is not None and self.end_dt is not None

    def to_metadata(self) -> dict[str, str | None]:
        return {
            "preset": self.preset,
            "granularity": self.granularity,
            "start_date": self.start_dt.date().isoformat() if self.start_dt else None,
            "end_date": (self.end_dt - timedelta(days=1)).date().isoformat() if self.end_dt else None,
            "prev_start_date": self.prev_start_dt.date().isoformat() if self.prev_start_dt else None,
            "prev_end_date": (self.prev_end_dt - timedelta(days=1)).date().isoformat() if self.prev_end_dt else None,
            "label": self.label,
        }


def _parse_iso_date(raw: str | None, field_name: str) -> date:
    if not raw or not isinstance(raw, str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Missing {field_name} for custom date range.",
        )
    text = raw.strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_name} format. Use YYYY-MM-DD.",
        ) from exc


def _utc_midnight(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


def resolve_date_range(
    *,
    preset: str = "30d",
    start_date: str | None = None,
    end_date: str | None = None,
    granularity: str | None = None,
    now: datetime | None = None,
) -> DateRangeWindow:
    """Resolve a preset or custom date range into exact UTC [start, end) windows."""
    clean_preset = (preset or "30d").strip().lower()
    if clean_preset not in ALLOWED_PRESETS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid date range preset. Supported: {', '.join(ALLOWED_PRESETS)}.",
        )

    ref_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    today = ref_now.date()
    end_exclusive = _utc_midnight(today + timedelta(days=1))

    if clean_preset == "all":
        start_dt = None
        end_dt = None
        prev_start = None
        prev_end = None
        default_gran = "monthly"
        label = "All time"
    elif clean_preset == "7d":
        days = 7
        start_dt = _utc_midnight(today - timedelta(days=days - 1))
        end_dt = end_exclusive
        prev_start = start_dt - timedelta(days=days)
        prev_end = start_dt
        default_gran = "daily"
        label = "Last 7 days"
    elif clean_preset == "30d":
        days = 30
        start_dt = _utc_midnight(today - timedelta(days=days - 1))
        end_dt = end_exclusive
        prev_start = start_dt - timedelta(days=days)
        prev_end = start_dt
        default_gran = "daily"
        label = "Last 30 days"
    elif clean_preset == "90d":
        days = 90
        start_dt = _utc_midnight(today - timedelta(days=days - 1))
        end_dt = end_exclusive
        prev_start = start_dt - timedelta(days=days)
        prev_end = start_dt
        default_gran = "weekly"
        label = "Last 90 days"
    elif clean_preset == "12m":
        days = 365
        start_dt = _utc_midnight(today - timedelta(days=days - 1))
        end_dt = end_exclusive
        prev_start = start_dt - timedelta(days=days)
        prev_end = start_dt
        default_gran = "monthly"
        label = "Last 12 months"
    else:
        d_start = _parse_iso_date(start_date, "start_date")
        d_end = _parse_iso_date(end_date, "end_date")
        if d_start > d_end:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="start_date must be on or before end_date.",
            )
        span_days = (d_end - d_start).days + 1
        if span_days > MAX_CUSTOM_RANGE_DAYS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Custom date range cannot exceed {MAX_CUSTOM_RANGE_DAYS} days.",
            )
        start_dt = _utc_midnight(d_start)
        end_dt = _utc_midnight(d_end + timedelta(days=1))
        prev_start = start_dt - timedelta(days=span_days)
        prev_end = start_dt
        default_gran = "daily" if span_days <= 45 else ("weekly" if span_days <= 180 else "monthly")
        label = f"{d_start.isoformat()} to {d_end.isoformat()}"

    chosen_gran = (granularity or default_gran).strip().lower()
    if chosen_gran not in ALLOWED_GRANULARITIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid granularity. Supported: {', '.join(ALLOWED_GRANULARITIES)}.",
        )

    return DateRangeWindow(
        preset=clean_preset,
        granularity=chosen_gran,
        start_dt=start_dt,
        end_dt=end_dt,
        prev_start_dt=prev_start,
        prev_end_dt=prev_end,
        label=label,
    )
