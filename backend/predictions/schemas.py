"""Strict Pydantic v2 schemas for prediction persistence and history endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class UpdatePredictionNotesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    user_notes: Optional[str] = Field(default=None, max_length=2000)


class PredictionRecord(BaseModel):
    id: str
    predicted_class: Literal["Bacterialblight", "Blast", "Brownspot", "Tungro"]
    confidence: float
    probabilities: Dict[str, float]
    image_width: Optional[int] = None
    image_height: Optional[int] = None
    source_type: Literal["upload", "sample"]
    original_filename: Optional[str] = None
    model_version: str
    inference_device: Optional[str] = None
    latency_ms: Optional[float] = None
    user_notes: Optional[str] = None
    image_stored: bool
    image_storage_status: Literal["not_retained", "stored", "failed", "pending"]
    image_url: Optional[str] = None
    explainability_available: bool = False
    description: Optional[str] = None
    created_at: datetime


class PredictionCreateResponse(BaseModel):
    record: PredictionRecord
    prediction: str
    confidence: float
    probabilities: Dict[str, float]
    heatmap_base64: Optional[str] = None
    pure_heatmap_base64: Optional[str] = None
    description: Optional[str] = None
    deduplicated: bool = False
    persistence_warning: Optional[str] = None


class PredictionListResponse(BaseModel):
    items: list[PredictionRecord]
    total: int
    page: int
    page_size: int
    total_pages: int


class ClassDistributionItem(BaseModel):
    code: str
    count: int
    percentage: float


class PredictionStatsResponse(BaseModel):
    total_predictions: int
    images_retained: int
    mean_confidence: float
    most_frequent_class: Optional[str] = None
    model_version: str
    class_distribution: list[ClassDistributionItem]


class DeletePredictionResponse(BaseModel):
    deleted: bool
    prediction_id: str
    images_deleted: int
    partial_failure: bool = False
    message: str


class DeleteHistoryResponse(BaseModel):
    predictions_deleted: int
    images_deleted: int
    failed_items: int = 0
    partial_failure: bool = False
    message: str
