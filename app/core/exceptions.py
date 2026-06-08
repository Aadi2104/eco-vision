"""
app/core/exceptions.py
──────────────────────
Domain-specific exception hierarchy.

All custom exceptions inherit from OxyCarbonBaseError so callers can
catch the entire family with a single `except OxyCarbonBaseError`.
FastAPI exception handlers registered in main.py convert these to
structured JSON responses with appropriate HTTP status codes.
"""

from __future__ import annotations


class OxyCarbonBaseError(Exception):
    """Root of the custom exception tree."""

    def __init__(self, message: str, *, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail or message

    def __repr__(self) -> str:  # pragma: no cover
        return f"{self.__class__.__name__}(message={self.message!r})"


# ── Storage / IO ──────────────────────────────────────────────────────────────

class FileStorageError(OxyCarbonBaseError):
    """Raised when a file cannot be saved or read from disk."""


class InvalidVideoError(OxyCarbonBaseError):
    """Raised when an uploaded file is not a valid / supported video."""


class VideoTooLargeError(OxyCarbonBaseError):
    """Raised when the uploaded video exceeds the configured size limit."""


class FrameExtractionError(OxyCarbonBaseError):
    """Raised when OpenCV fails to extract frames from a video."""


# ── Analysis ──────────────────────────────────────────────────────────────────

class AnalysisNotFoundError(OxyCarbonBaseError):
    """Raised when no analysis record matches the requested ID."""


class AnalysisAlreadyRunningError(OxyCarbonBaseError):
    """Raised when a second run is triggered while one is already active."""


class AnalysisPipelineError(OxyCarbonBaseError):
    """Raised when the analysis pipeline encounters an unrecoverable error."""


# ── Vegetation ────────────────────────────────────────────────────────────────

class VegetationDetectionError(OxyCarbonBaseError):
    """Raised when the ExG vegetation detection step fails."""


# ── PlantNet ──────────────────────────────────────────────────────────────────

class PlantNetAPIError(OxyCarbonBaseError):
    """Raised when the PlantNet API returns an error or unexpected payload."""


class PlantNetAuthError(PlantNetAPIError):
    """Raised when the PlantNet API rejects our credentials (HTTP 401/403)."""


class PlantNetRateLimitError(PlantNetAPIError):
    """Raised when the PlantNet API rate-limits our requests (HTTP 429)."""


# ── Report ────────────────────────────────────────────────────────────────────

class ReportGenerationError(OxyCarbonBaseError):
    """Raised when PDF / summary report generation fails."""


# ── Validation ────────────────────────────────────────────────────────────────

class ValidationError(OxyCarbonBaseError):
    """Raised on invalid input that doesn't map to an HTTP 422 Pydantic error."""
