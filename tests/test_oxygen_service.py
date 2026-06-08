"""
tests/test_oxygen_service.py
─────────────────────────────
Unit tests for OxygenService.
"""

from __future__ import annotations

import pytest

from app.services.oxygen_service import OxygenService


class TestOxygenService:
    def setup_method(self) -> None:
        self.svc = OxygenService()

    def test_estimate_oxygen_zero_vegetation(self) -> None:
        o2 = self.svc.estimate_oxygen(0.0)
        assert o2 == 0.0

    def test_estimate_oxygen_full_vegetation(self) -> None:
        o2 = self.svc.estimate_oxygen(100.0, assumed_area_m2=1000.0)
        # 1000 m² × 5 g/m²/hr = 5000
        assert pytest.approx(o2, rel=1e-3) == 5000.0

    def test_estimate_oxygen_partial(self) -> None:
        o2 = self.svc.estimate_oxygen(50.0, assumed_area_m2=1000.0)
        assert pytest.approx(o2, rel=1e-3) == 2500.0

    def test_estimate_co2_zero_trees(self) -> None:
        co2 = self.svc.estimate_co2(0)
        assert co2 == 0.0

    def test_estimate_co2_positive(self) -> None:
        co2 = self.svc.estimate_co2(10)
        assert co2 > 0

    def test_environment_score_is_bounded(self) -> None:
        score = self.svc.generate_environment_score(
            vegetation_percentage=100.0,
            estimated_tree_regions=1000,
            oxygen_g_per_hour=100_000.0,
        )
        assert 0.0 <= score <= 100.0

    def test_environment_score_increases_with_vegetation(self) -> None:
        low = self.svc.generate_environment_score(10.0, 1, 50.0)
        high = self.svc.generate_environment_score(80.0, 10, 500.0)
        assert high > low

    def test_compute_all_returns_estimate(self) -> None:
        est = self.svc.compute_all(vegetation_percentage=40.0, estimated_tree_regions=5)
        assert est.oxygen_g_per_hour >= 0
        assert est.co2_kg_per_year >= 0
        assert 0 <= est.environment_score <= 100

    def test_compute_all_low_vegetation_has_low_score(self) -> None:
        est = self.svc.compute_all(vegetation_percentage=2.0, estimated_tree_regions=0)
        assert est.environment_score < 20
