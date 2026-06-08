"""
app/schemas/vegetation.py
─────────────────────────
Data-transfer objects for vegetation detection results.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class VegetationRegion(BaseModel):
    """A single contiguous vegetation patch found in one frame."""

    region_id: int
    area_px: int
    bounding_box: tuple[int, int, int, int]   # x, y, w, h
    centroid: tuple[float, float]


class FrameVegetationResult(BaseModel):
    """Per-frame vegetation analysis output."""

    frame_index: int
    vegetation_ratio: float = Field(ge=0.0, le=1.0)
    regions: list[VegetationRegion] = Field(default_factory=list)
    exg_mean: float
    exg_max: float


class AggregatedVegetationResult(BaseModel):
    """Summary across all analysed frames."""

    total_frames: int
    vegetation_percentage: float = Field(ge=0.0, le=100.0)
    estimated_tree_regions: int
    frame_results: list[FrameVegetationResult] = Field(default_factory=list)
    # Path to a representative mask image (saved to disk)
    sample_mask_path: str | None = None
