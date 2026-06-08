"""
app/schemas/report.py
─────────────────────
Data classes that the report service assembles before rendering to PDF.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class EnvironmentMetrics(BaseModel):
    vegetation_percentage: float
    estimated_tree_regions: int
    oxygen_estimate_g_per_hour: float
    co2_estimate_kg_per_year: float
    environment_score: float


class SpeciesSummary(BaseModel):
    species_name: str
    common_name: str | None = None
    confidence_score: float
    family: str | None = None


class ReportData(BaseModel):
    """All data required to render a full analysis report."""

    analysis_id: str
    video_name: str
    generated_at: datetime
    frames_processed: int
    metrics: EnvironmentMetrics
    top_species: list[SpeciesSummary]
    observations: list[str]   # textual commentary lines
