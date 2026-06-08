"""
app/core/constants.py
─────────────────────
Static, non-configurable constants used across the application.
"""

from __future__ import annotations

# ── Video ─────────────────────────────────────────────────────────────────────
ALLOWED_VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".mov", ".avi"})
ALLOWED_VIDEO_MIMETYPES: frozenset[str] = frozenset(
    {"video/mp4", "video/quicktime", "video/x-msvideo"}
)

# ── Vegetation (Excess Green Index) ──────────────────────────────────────────
# ExG = 2·G − R − B  (all channels normalised 0-1)
EXG_THRESHOLD: float = 0.15          # pixels above this are "vegetation"
MIN_VEGETATION_CONTOUR_AREA: int = 500  # px² — ignore tiny noise patches

# ── Oxygen & CO₂ estimation ──────────────────────────────────────────────────
# Very rough empirical constants for a demonstration platform.
# 1 m² of broadleaf canopy produces ≈ 5 g O₂ / hour in daylight.
O2_GRAMS_PER_M2_PER_HOUR: float = 5.0
# A mature tree absorbs ≈ 21 kg CO₂ / year on average.
CO2_KG_PER_TREE_PER_YEAR: float = 21.0
# Assume 1 "tree region" represents a canopy of ~25 m²
M2_PER_TREE_REGION: float = 25.0

# ── Analysis Status ──────────────────────────────────────────────────────────
class AnalysisStatus:
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

# ── PlantNet ──────────────────────────────────────────────────────────────────
PLANTNET_MAX_IMAGES: int = 5          # API allows up to 5 images per request
PLANTNET_MIN_SCORE: float = 0.05      # drop results below 5 % confidence
PLANTNET_ORGANS: list[str] = ["leaf", "flower", "fruit", "bark", "auto"]

# ── Report ────────────────────────────────────────────────────────────────────
REPORT_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"
PDF_PAGE_MARGIN_MM: int = 20

# ── API ───────────────────────────────────────────────────────────────────────
API_V1_PREFIX: str = "/api/v1"
DEFAULT_PAGE_SIZE: int = 20
MAX_PAGE_SIZE: int = 100
