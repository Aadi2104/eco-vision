"""
app/services/plantnet_service.py
──────────────────────────────────
Wraps the PlantNet v2 REST API for plant species identification.

Workflow:
  1. Select a sample of representative frames with high vegetation content
  2. Encode frames as JPEG bytes
  3. POST multipart/form-data to PlantNet
  4. Parse the ranked species results
"""

from __future__ import annotations

import io
from typing import Any

import httpx
import numpy as np

from app.core.config import get_settings
from app.core.constants import (
    PLANTNET_MAX_IMAGES,
    PLANTNET_MIN_SCORE,
    PLANTNET_ORGANS,
)
from app.core.exceptions import (
    PlantNetAPIError,
    PlantNetAuthError,
    PlantNetRateLimitError,
)
from app.core.logger import get_logger
from app.schemas.vegetation import FrameVegetationResult
from app.utils.image_utils import encode_image_to_bytes, resize_for_api

logger = get_logger(__name__)
_settings = get_settings()


class SpeciesResult:
    """Lightweight result from PlantNet (not a DB model)."""

    __slots__ = ("species_name", "common_name", "confidence_score", "family", "genus")

    def __init__(
        self,
        species_name: str,
        common_name: str | None,
        confidence_score: float,
        family: str | None = None,
        genus: str | None = None,
    ) -> None:
        self.species_name = species_name
        self.common_name = common_name
        self.confidence_score = confidence_score
        self.family = family
        self.genus = genus

    def __repr__(self) -> str:
        return f"<SpeciesResult {self.species_name} score={self.confidence_score:.2%}>"


class PlantNetService:
    """Identifies plant species using the PlantNet REST API."""

    def __init__(self) -> None:
        self._api_key = _settings.PLANTNET_API_KEY
        self._base_url = _settings.PLANTNET_API_URL

    # ──────────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────────

    def identify_species(
        self,
        frames: list[np.ndarray],
        frame_results: list[FrameVegetationResult],
    ) -> list[SpeciesResult]:
        """Select sample frames and call PlantNet.

        Returns a list of SpeciesResult sorted by confidence descending.
        Falls back to an empty list (with a warning) if the API key is missing.
        """
        if not self._api_key:
            logger.warning(
                "PLANTNET_API_KEY not configured. Skipping species identification."
            )
            return []

        sample_frames = self._select_sample_frames(frames, frame_results)
        if not sample_frames:
            logger.warning("No suitable frames for PlantNet identification.")
            return []

        return self._call_api(sample_frames)

    # ──────────────────────────────────────────────────────────────────────────
    # Internal helpers
    # ──────────────────────────────────────────────────────────────────────────

    def _select_sample_frames(
        self,
        frames: list[np.ndarray],
        frame_results: list[FrameVegetationResult],
    ) -> list[np.ndarray]:
        """Pick frames with the highest vegetation ratio (up to PLANTNET_MAX_IMAGES)."""
        if not frame_results:
            return frames[: PLANTNET_MAX_IMAGES]

        sorted_results = sorted(frame_results, key=lambda r: r.vegetation_ratio, reverse=True)
        sample: list[np.ndarray] = []
        for fr in sorted_results[: PLANTNET_MAX_IMAGES]:
            idx = fr.frame_index
            if idx < len(frames):
                sample.append(frames[idx])
        return sample

    def upload_sample(self, frame: np.ndarray) -> bytes:
        """Encode a single frame for multipart upload."""
        small = resize_for_api(frame, max_side=800)
        return encode_image_to_bytes(small, ext=".jpg")

    def _call_api(self, frames: list[np.ndarray]) -> list[SpeciesResult]:
        """POST images to PlantNet and return parsed results."""
        url = f"{self._base_url}?api-key={self._api_key}&lang=en"

        files: list[tuple[str, Any]] = []
        data: list[tuple[str, str]] = []

        for i, frame in enumerate(frames):
            img_bytes = self.upload_sample(frame)
            files.append(("images", (f"frame_{i}.jpg", io.BytesIO(img_bytes), "image/jpeg")))
            data.append(("organs", PLANTNET_ORGANS[i % len(PLANTNET_ORGANS)]))

        logger.info("Calling PlantNet API with %d images …", len(files))

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(url, files=files, data=data)
        except httpx.RequestError as exc:
            raise PlantNetAPIError(f"PlantNet request failed: {exc}") from exc

        return self.parse_response(response)

    def parse_response(self, response: httpx.Response) -> list[SpeciesResult]:
        """Convert a PlantNet HTTP response to a list of SpeciesResult."""
        if response.status_code == 401:
            raise PlantNetAuthError("PlantNet API key is invalid or missing.")
        if response.status_code == 403:
            raise PlantNetAuthError("Access to PlantNet API was forbidden.")
        if response.status_code == 429:
            raise PlantNetRateLimitError("PlantNet API rate limit exceeded.")
        if response.status_code == 404:
            logger.warning("PlantNet returned 404 – no species found for the provided images.")
            return []
        if not response.is_success:
            raise PlantNetAPIError(
                f"PlantNet API returned HTTP {response.status_code}: {response.text[:200]}"
            )

        try:
            payload: dict = response.json()
        except Exception as exc:
            raise PlantNetAPIError(f"PlantNet response is not valid JSON: {exc}") from exc

        results: list[SpeciesResult] = []
        for hit in payload.get("results", []):
            score: float = float(hit.get("score", 0.0))
            if score < PLANTNET_MIN_SCORE:
                continue

            species_info: dict = hit.get("species", {})
            sci_name: str = species_info.get("scientificNameWithoutAuthor", "Unknown")
            common_names: list[str] = species_info.get("commonNames", [])
            common_name: str | None = common_names[0] if common_names else None
            family: str | None = (species_info.get("family") or {}).get("scientificNameWithoutAuthor")
            genus: str | None = (species_info.get("genus") or {}).get("scientificNameWithoutAuthor")

            results.append(
                SpeciesResult(
                    species_name=sci_name,
                    common_name=common_name,
                    confidence_score=round(score, 4),
                    family=family,
                    genus=genus,
                )
            )

        results.sort(key=lambda r: r.confidence_score, reverse=True)
        logger.info("PlantNet identified %d species above threshold.", len(results))
        return results
