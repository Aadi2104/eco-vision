"""
app/schemas/analysis.py
────────────────────────
Request / response Pydantic models for the analysis API.

These are separate from the DB models so we can evolve the API contract
independently of the database schema.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UploadResponse(BaseModel):
    """Returned immediately after a video is accepted."""

    analysis_id: str
    video_name: str
    message: str = "Video uploaded successfully. Use /run to start analysis."


class RunAnalysisResponse(BaseModel):
    """Returned when a background analysis task is triggered."""

    analysis_id: str
    status: str
    message: str


class SpeciesResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    species_name: str
    common_name: str | None = None
    confidence_score: float
    family: str | None = None
    genus: str | None = None


class AnalysisResult(BaseModel):
    """Full analysis result returned by GET /analysis/{id}."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    video_name: str
    status: str
    upload_timestamp: datetime
    created_at: datetime
    updated_at: datetime

    # Result fields (present only when status == "completed")
    vegetation_percentage: float | None = None
    estimated_tree_regions: int | None = None
    oxygen_estimate_g_per_hour: float | None = None
    co2_estimate_kg_per_year: float | None = None
    environment_score: float | None = None
    frames_processed: int | None = None
    report_path: str | None = None
    error_message: str | None = None

    species_detections: list[SpeciesResult] = Field(default_factory=list)


class AnalysisSummary(BaseModel):
    """Lightweight row used in the list endpoint."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    video_name: str
    status: str
    upload_timestamp: datetime
    vegetation_percentage: float | None = None
    environment_score: float | None = None
    created_at: datetime


class AnalysisListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[AnalysisSummary]
