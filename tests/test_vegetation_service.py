"""
tests/test_vegetation_service.py
──────────────────────────────────
Unit tests for VegetationService and image utility functions.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.services.vegetation_service import VegetationService
from app.utils.image_utils import compute_exg, threshold_exg, clean_mask


class TestExgCalculation:
    def test_green_frame_has_positive_exg(self, green_frame: np.ndarray) -> None:
        exg = compute_exg(green_frame)
        assert exg.mean() > 0.3, "Green frame should produce strongly positive ExG"

    def test_grey_frame_has_near_zero_exg(self, grey_frame: np.ndarray) -> None:
        exg = compute_exg(grey_frame)
        assert abs(exg.mean()) < 0.05, "Grey frame ExG should be near zero"

    def test_exg_output_shape_matches_input(self, green_frame: np.ndarray) -> None:
        exg = compute_exg(green_frame)
        assert exg.shape == green_frame.shape[:2]

    def test_exg_dtype_is_float32(self, green_frame: np.ndarray) -> None:
        exg = compute_exg(green_frame)
        assert exg.dtype == np.float32


class TestThresholdExg:
    def test_green_frame_threshold_mostly_white(self, green_frame: np.ndarray) -> None:
        exg = compute_exg(green_frame)
        mask = threshold_exg(exg, threshold=0.15)
        white_ratio = np.count_nonzero(mask) / mask.size
        assert white_ratio > 0.8

    def test_grey_frame_threshold_mostly_black(self, grey_frame: np.ndarray) -> None:
        exg = compute_exg(grey_frame)
        mask = threshold_exg(exg, threshold=0.15)
        black_ratio = 1 - np.count_nonzero(mask) / mask.size
        assert black_ratio > 0.95

    def test_mask_is_binary(self, green_frame: np.ndarray) -> None:
        exg = compute_exg(green_frame)
        mask = threshold_exg(exg, threshold=0.15)
        unique_vals = set(np.unique(mask).tolist())
        assert unique_vals.issubset({0, 255})


class TestVegetationService:
    def setup_method(self) -> None:
        self.svc = VegetationService()

    def test_detect_vegetation_green_frame(self, green_frame: np.ndarray) -> None:
        mask, ratio = self.svc.detect_vegetation(green_frame)
        assert ratio > 0.7, f"Expected >70% vegetation, got {ratio:.1%}"

    def test_detect_vegetation_grey_frame(self, grey_frame: np.ndarray) -> None:
        mask, ratio = self.svc.detect_vegetation(grey_frame)
        assert ratio < 0.1, f"Expected <10% vegetation, got {ratio:.1%}"

    def test_segment_regions_green_frame(self, green_frame: np.ndarray) -> None:
        mask, _ = self.svc.detect_vegetation(green_frame)
        regions = self.svc.segment_regions(mask, min_area=100)
        assert len(regions) >= 1

    def test_analyse_frames_returns_aggregate(self, green_frame: np.ndarray) -> None:
        result = self.svc.analyse_frames([green_frame] * 5)
        assert result.total_frames == 5
        assert result.vegetation_percentage > 50

    def test_analyse_frames_raises_on_empty(self) -> None:
        from app.core.exceptions import VegetationDetectionError
        with pytest.raises(VegetationDetectionError):
            self.svc.analyse_frames([])

    def test_estimate_tree_regions_median(self) -> None:
        from app.schemas.vegetation import FrameVegetationResult, VegetationRegion

        def _r(i: int) -> VegetationRegion:
            return VegetationRegion(region_id=i, area_px=100, bounding_box=(0, 0, 10, 10), centroid=(5.0, 5.0))

        results = [
            FrameVegetationResult(
                frame_index=i, vegetation_ratio=0.5,
                regions=[_r(j) for j in range(n)],
                exg_mean=0.2, exg_max=0.8,
            )
            for i, n in enumerate([2, 3, 4, 3, 2])
        ]
        est = self.svc.estimate_tree_regions(results)
        assert est == 3   # median of [2,3,4,3,2]
