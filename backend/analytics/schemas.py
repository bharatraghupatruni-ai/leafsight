"""Strict Pydantic v2 response schemas for user and admin analytics."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class DateRangeMeta(BaseModel):
    preset: str
    granularity: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    prev_start_date: Optional[str] = None
    prev_end_date: Optional[str] = None
    label: str


class AnalyticsOverview(BaseModel):
    total_predictions: int
    total_all_time: int
    average_confidence: float
    min_confidence: float
    max_confidence: float
    most_frequent_class: Optional[str] = None
    distinct_classes_detected: int
    images_retained: int
    image_retention_rate: float


class ClassAnalyticsItem(BaseModel):
    code: str
    count: int
    percentage: float
    relative_frequency: float
    average_confidence: float
    min_confidence: float
    max_confidence: float


class TimeSeriesBucket(BaseModel):
    bucket: str
    count: int


class ConfidenceBand(BaseModel):
    label: str
    count: int


class ClassDeltaItem(BaseModel):
    code: str
    current_count: int
    previous_count: int
    delta_count: int


class PeriodComparison(BaseModel):
    has_previous_window: bool
    has_previous_data: bool
    previous_total: int = 0
    count_delta: Optional[int] = None
    count_change_pct: Optional[float] = None
    previous_average_confidence: Optional[float] = None
    confidence_delta: Optional[float] = None
    class_deltas: list[ClassDeltaItem] = Field(default_factory=list)


class UserAnalyticsResponse(BaseModel):
    disclaimer: str
    range: DateRangeMeta
    selected_class: Optional[str] = None
    overview: AnalyticsOverview
    disease_distribution: list[ClassAnalyticsItem]
    activity_series: list[TimeSeriesBucket]
    confidence_bands: list[ConfidenceBand]
    period_comparison: PeriodComparison
    insights: list[str]


class AdminUserStats(BaseModel):
    total_users: int
    active_users: int
    disabled_users: int
    verified_users: int
    new_in_period: int


class AdminActivitySummaryItem(BaseModel):
    action: str
    count: int
    last_occurred_at: Optional[str] = None


class AdminServiceHealth(BaseModel):
    model_loaded: bool
    inference_device: str
    database_status: str


class AdminAnalyticsResponse(BaseModel):
    disclaimer: str
    range: DateRangeMeta
    users: AdminUserStats
    registrations_series: list[TimeSeriesBucket]
    predictions: AnalyticsOverview
    disease_distribution: list[ClassAnalyticsItem]
    predictions_series: list[TimeSeriesBucket]
    confidence_bands: list[ConfidenceBand]
    recent_activity_summary: list[AdminActivitySummaryItem]
    service_health: AdminServiceHealth
