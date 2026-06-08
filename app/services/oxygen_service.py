"""
app/services/oxygen_service.py
───────────────────────────────
Estimates oxygen production and CO₂ absorption from vegetation metrics.

These are simplified empirical models intended for educational / demo use.
The constants are documented in app/core/constants.py.
"""

from __future__ import annotations

import math

from app.core.constants import (
    CO2_KG_PER_TREE_PER_YEAR,
    M2_PER_TREE_REGION,
    O2_GRAMS_PER_M2_PER_HOUR,
)
from app.core.logger import get_logger

logger = get_logger(__name__)


class EnvironmentEstimate:
    """Simple container returned by OxygenService methods."""

    __slots__ = (
        "oxygen_g_per_hour",
        "co2_kg_per_year",
        "environment_score",
    )

    def __init__(
        self,
        oxygen_g_per_hour: float,
        co2_kg_per_year: float,
        environment_score: float,
    ) -> None:
        self.oxygen_g_per_hour = oxygen_g_per_hour
        self.co2_kg_per_year = co2_kg_per_year
        self.environment_score = environment_score


class OxygenService:
    """Produces environmental estimates from vegetation data."""

    def estimate_oxygen(
        self,
        vegetation_percentage: float,
        frame_width_px: int = 1920,
        frame_height_px: int = 1080,
        assumed_area_m2: float = 1000.0,
    ) -> float:
        """Estimate O₂ production in grams per hour.

        Parameters
        ----------
        vegetation_percentage : float
            Fraction of the scene occupied by vegetation (0–100).
        frame_width_px, frame_height_px : int
            Frame dimensions used to scale the assumed real-world area.
        assumed_area_m2 : float
            Assumed total area (m²) that the scene represents.
        """
        veg_fraction = vegetation_percentage / 100.0
        vegetated_area_m2 = assumed_area_m2 * veg_fraction
        o2_g_per_hour = vegetated_area_m2 * O2_GRAMS_PER_M2_PER_HOUR
        return round(o2_g_per_hour, 3)

    def estimate_co2(self, estimated_tree_regions: int) -> float:
        """Estimate CO₂ absorption in kg per year.

        Uses: trees × area_per_tree_region × absorption_rate
        """
        area_m2 = estimated_tree_regions * M2_PER_TREE_REGION
        # Convert m² to equivalent tree count for the annual model
        equivalent_trees = area_m2 / M2_PER_TREE_REGION
        co2_kg_per_year = equivalent_trees * CO2_KG_PER_TREE_PER_YEAR
        return round(co2_kg_per_year, 3)

    def generate_environment_score(
        self,
        vegetation_percentage: float,
        estimated_tree_regions: int,
        oxygen_g_per_hour: float,
    ) -> float:
        """Produce a 0–100 composite environment health score.

        Weighting:
          - 50 % vegetation cover  (50 % coverage → 50 pts)
          - 30 % tree region count (log-scaled; normalised to 30 pts)
          - 20 % oxygen production (log-scaled; normalised to 20 pts)
        """
        veg_score = min(vegetation_percentage, 100.0) * 0.5

        # log1p smooths out huge outliers
        tree_score = min(math.log1p(estimated_tree_regions) / math.log1p(20), 1.0) * 30.0

        o2_score = min(math.log1p(oxygen_g_per_hour) / math.log1p(5000), 1.0) * 20.0

        total = veg_score + tree_score + o2_score
        return round(min(total, 100.0), 2)

    def compute_all(
        self,
        vegetation_percentage: float,
        estimated_tree_regions: int,
    ) -> EnvironmentEstimate:
        """Convenience method: compute all three metrics at once."""
        o2 = self.estimate_oxygen(vegetation_percentage)
        co2 = self.estimate_co2(estimated_tree_regions)
        score = self.generate_environment_score(vegetation_percentage, estimated_tree_regions, o2)

        logger.info(
            "Environment estimate: O₂=%.1f g/h, CO₂=%.1f kg/yr, score=%.1f/100",
            o2, co2, score,
        )
        return EnvironmentEstimate(
            oxygen_g_per_hour=o2,
            co2_kg_per_year=co2,
            environment_score=score,
        )
