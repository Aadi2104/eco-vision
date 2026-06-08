"""
app/services/vegetation_service.py
────────────────────────────────────
Vegetation detection and segmentation using the Excess Green (ExG) index.

Pipeline for each frame:
  1. Compute ExG map
  2. Threshold → binary mask
  3. Morphological clean-up
  4. Find contours (vegetation regions)
  5. Aggregate stats across all frames
"""

from __future__ import annotations

import statistics
from pathlib import Path

import cv2
import numpy as np

from app.core.config import get_settings
from app.core.constants import EXG_THRESHOLD, MIN_VEGETATION_CONTOUR_AREA
from app.core.exceptions import VegetationDetectionError
from app.core.logger import get_logger
from app.schemas.vegetation import (
    AggregatedVegetationResult,
    FrameVegetationResult,
    VegetationRegion,
)
from app.utils.image_utils import (
    clean_mask,
    compute_exg,
    find_vegetation_contours,
    threshold_exg,
)

logger = get_logger(__name__)
_settings = get_settings()


class VegetationService:
    """Detects and quantifies vegetation in a sequence of video frames."""

    # ──────────────────────────────────────────────────────────────────────────

    def calculate_exg(self, frame: np.ndarray) -> np.ndarray:
        """Return the ExG map for a single BGR frame."""
        return compute_exg(frame)

    def detect_vegetation(
        self, frame: np.ndarray, threshold: float = EXG_THRESHOLD
    ) -> tuple[np.ndarray, float]:
        """Return (binary_mask, vegetation_ratio) for *frame*.

        vegetation_ratio is in [0, 1].
        """
        exg = compute_exg(frame)
        raw_mask = threshold_exg(exg, threshold)
        mask = clean_mask(raw_mask)
        total_pixels = mask.size
        veg_pixels = int(np.count_nonzero(mask))
        ratio = veg_pixels / total_pixels if total_pixels else 0.0
        return mask, ratio

    def segment_regions(
        self, mask: np.ndarray, min_area: int = MIN_VEGETATION_CONTOUR_AREA
    ) -> list[VegetationRegion]:
        """Extract individual vegetation patches from a binary mask."""
        contours = find_vegetation_contours(mask, min_area=min_area)
        regions: list[VegetationRegion] = []
        for idx, contour in enumerate(contours):
            x, y, w, h = cv2.boundingRect(contour)
            moments = cv2.moments(contour)
            cx = moments["m10"] / moments["m00"] if moments["m00"] else x + w / 2
            cy = moments["m01"] / moments["m00"] if moments["m00"] else y + h / 2
            regions.append(
                VegetationRegion(
                    region_id=idx,
                    area_px=int(cv2.contourArea(contour)),
                    bounding_box=(x, y, w, h),
                    centroid=(round(cx, 2), round(cy, 2)),
                )
            )
        return regions

    def estimate_tree_regions(self, frame_results: list[FrameVegetationResult]) -> int:
        """Heuristically estimate the number of distinct tree canopy regions.

        Strategy: take the median region count across sampled frames and
        round to the nearest integer.  This reduces noise from frames that
        catch a pan/blur moment.
        """
        if not frame_results:
            return 0
        counts = [len(fr.regions) for fr in frame_results]
        return max(0, round(statistics.median(counts)))

    def analyse_frames(self, frames: list[np.ndarray]) -> AggregatedVegetationResult:
        """Run the full vegetation pipeline over a list of frames.

        Returns an AggregatedVegetationResult with per-frame detail and
        summary statistics.
        """
        if not frames:
            raise VegetationDetectionError("No frames provided for vegetation analysis.")

        frame_results: list[FrameVegetationResult] = []
        best_mask: np.ndarray | None = None
        best_ratio = -1.0

        for idx, frame in enumerate(frames):
            try:
                exg = compute_exg(frame)
                mask, ratio = self.detect_vegetation(frame)
                regions = self.segment_regions(mask)

                frame_results.append(
                    FrameVegetationResult(
                        frame_index=idx,
                        vegetation_ratio=float(ratio),
                        regions=regions,
                        exg_mean=float(np.mean(exg)),
                        exg_max=float(np.max(exg)),
                    )
                )

                if ratio > best_ratio:
                    best_ratio = ratio
                    best_mask = mask

            except Exception as exc:
                logger.warning("Skipping frame %d due to error: %s", idx, exc)
                continue

        if not frame_results:
            raise VegetationDetectionError("Vegetation detection failed on all frames.")

        avg_ratio = statistics.mean(fr.vegetation_ratio for fr in frame_results)
        tree_regions = self.estimate_tree_regions(frame_results)

        # Optionally save the best mask for reporting
        mask_path: str | None = None
        if best_mask is not None:
            try:
                mask_dir = _settings.upload_path / "masks"
                mask_dir.mkdir(parents=True, exist_ok=True)
                import uuid
                mask_file = mask_dir / f"{uuid.uuid4()}_mask.png"
                cv2.imwrite(str(mask_file), best_mask)
                mask_path = str(mask_file)
            except Exception as exc:
                logger.warning("Could not save sample mask: %s", exc)

        logger.info(
            "Vegetation analysis complete: %.1f%% vegetation, ~%d tree regions across %d frames.",
            avg_ratio * 100, tree_regions, len(frame_results),
        )

        return AggregatedVegetationResult(
            total_frames=len(frame_results),
            vegetation_percentage=round(avg_ratio * 100, 2),
            estimated_tree_regions=tree_regions,
            frame_results=frame_results,
            sample_mask_path=mask_path,
        )
