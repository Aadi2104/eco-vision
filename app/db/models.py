"""
app/db/models.py
────────────────
SQLModel ORM models — Analysis and SpeciesDetection.

Strategy: define SpeciesDetection first with NO back_populates reference
to Analysis, then define Analysis with a Relationship to SpeciesDetection
using the real class (already defined, no forward reference needed).
"""

# NOTE: do NOT use `from __future__ import annotations` here —
# it breaks SQLAlchemy's runtime relationship resolution.

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlmodel import Field, Relationship, SQLModel


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def _new_uuid() -> str:
    return str(uuid.uuid4())


# ── SpeciesDetection — no back-reference to Analysis here ────────────────────

class SpeciesDetection(SQLModel, table=True):
    __tablename__ = "species_detection"

    id: Optional[int] = Field(default=None, primary_key=True)
    analysis_id: str = Field(foreign_key="analysis.id", index=True)
    species_name: str = Field(index=True)
    common_name: Optional[str] = Field(default=None)
    confidence_score: float = Field(ge=0.0, le=1.0)
    family: Optional[str] = Field(default=None)
    genus: Optional[str] = Field(default=None)

    analysis: Optional["Analysis"] = Relationship(back_populates="species_detections")


# ── Analysis — references SpeciesDetection which is already fully defined ─────

class Analysis(SQLModel, table=True):
    __tablename__ = "analysis"

    id: str = Field(default_factory=_new_uuid, primary_key=True)
    video_name: str
    upload_timestamp: datetime = Field(default_factory=_utcnow)
    status: str = Field(default="pending", index=True)

    vegetation_percentage: Optional[float] = Field(default=None)
    estimated_tree_regions: Optional[int] = Field(default=None)
    oxygen_estimate_g_per_hour: Optional[float] = Field(default=None)
    co2_estimate_kg_per_year: Optional[float] = Field(default=None)
    environment_score: Optional[float] = Field(default=None)
    frames_processed: Optional[int] = Field(default=None)
    video_path: Optional[str] = Field(default=None)
    report_path: Optional[str] = Field(default=None)
    error_message: Optional[str] = Field(default=None)

    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)

    species_detections: List[SpeciesDetection] = Relationship(
        back_populates="analysis",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


# ── Read schemas (plain Pydantic — no `table=True`) ───────────────────────────

class SpeciesDetectionRead(SQLModel):
    id: int
    analysis_id: str
    species_name: str
    common_name: Optional[str] = None
    confidence_score: float
    family: Optional[str] = None
    genus: Optional[str] = None


class AnalysisRead(SQLModel):
    id: str
    video_name: str
    upload_timestamp: datetime
    status: str
    vegetation_percentage: Optional[float] = None
    estimated_tree_regions: Optional[int] = None
    oxygen_estimate_g_per_hour: Optional[float] = None
    co2_estimate_kg_per_year: Optional[float] = None
    environment_score: Optional[float] = None
    frames_processed: Optional[int] = None
    report_path: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    species_detections: List[SpeciesDetectionRead] = []
