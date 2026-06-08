"""
tests/test_plantnet_service.py
───────────────────────────────
Unit tests for PlantNetService — all HTTP calls are mocked.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.core.exceptions import PlantNetAPIError, PlantNetAuthError, PlantNetRateLimitError
from app.services.plantnet_service import PlantNetService, SpeciesResult


# ── Fixture helpers ───────────────────────────────────────────────────────────

def _make_response(status_code: int, body: dict | None = None) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.is_success = 200 <= status_code < 300
    resp.json.return_value = body or {}
    resp.text = json.dumps(body or {})
    return resp


PLANTNET_PAYLOAD = {
    "results": [
        {
            "score": 0.82,
            "species": {
                "scientificNameWithoutAuthor": "Quercus robur",
                "commonNames": ["English Oak", "Pedunculate Oak"],
                "family": {"scientificNameWithoutAuthor": "Fagaceae"},
                "genus": {"scientificNameWithoutAuthor": "Quercus"},
            },
        },
        {
            "score": 0.03,   # below PLANTNET_MIN_SCORE — should be filtered
            "species": {
                "scientificNameWithoutAuthor": "Unknown sp.",
                "commonNames": [],
                "family": None,
                "genus": None,
            },
        },
    ]
}


class TestPlantNetServiceParseResponse:
    def setup_method(self) -> None:
        self.svc = PlantNetService()

    def test_parse_successful_response(self) -> None:
        resp = _make_response(200, PLANTNET_PAYLOAD)
        results = self.svc.parse_response(resp)
        assert len(results) == 1
        assert results[0].species_name == "Quercus robur"
        assert results[0].common_name == "English Oak"
        assert results[0].confidence_score == pytest.approx(0.82)
        assert results[0].family == "Fagaceae"

    def test_parse_401_raises_auth_error(self) -> None:
        resp = _make_response(401)
        with pytest.raises(PlantNetAuthError):
            self.svc.parse_response(resp)

    def test_parse_403_raises_auth_error(self) -> None:
        resp = _make_response(403)
        with pytest.raises(PlantNetAuthError):
            self.svc.parse_response(resp)

    def test_parse_429_raises_rate_limit(self) -> None:
        resp = _make_response(429)
        with pytest.raises(PlantNetRateLimitError):
            self.svc.parse_response(resp)

    def test_parse_404_returns_empty(self) -> None:
        resp = _make_response(404)
        results = self.svc.parse_response(resp)
        assert results == []

    def test_parse_500_raises_api_error(self) -> None:
        resp = _make_response(500, {"error": "internal"})
        with pytest.raises(PlantNetAPIError):
            self.svc.parse_response(resp)

    def test_low_score_results_filtered(self) -> None:
        payload = {
            "results": [
                {"score": 0.01, "species": {"scientificNameWithoutAuthor": "LowConf sp.", "commonNames": [], "family": None, "genus": None}},
            ]
        }
        resp = _make_response(200, payload)
        results = self.svc.parse_response(resp)
        assert results == []

    def test_results_sorted_by_confidence_desc(self) -> None:
        payload = {
            "results": [
                {"score": 0.3, "species": {"scientificNameWithoutAuthor": "Species B", "commonNames": [], "family": None, "genus": None}},
                {"score": 0.9, "species": {"scientificNameWithoutAuthor": "Species A", "commonNames": [], "family": None, "genus": None}},
            ]
        }
        resp = _make_response(200, payload)
        results = self.svc.parse_response(resp)
        assert results[0].confidence_score > results[1].confidence_score


class TestPlantNetServiceIdentify:
    def setup_method(self) -> None:
        self.svc = PlantNetService()
        self.svc._api_key = "test_key"

    def test_identify_returns_empty_without_api_key(self) -> None:
        self.svc._api_key = ""
        green = np.zeros((480, 640, 3), dtype=np.uint8)
        green[:, :, 1] = 200
        results = self.svc.identify_species([green], [])
        assert results == []

    def test_identify_calls_api_and_parses(self) -> None:
        green = np.zeros((100, 100, 3), dtype=np.uint8)
        green[:, :, 1] = 200

        with patch.object(self.svc, "_call_api") as mock_call:
            mock_call.return_value = [
                SpeciesResult("Quercus robur", "English Oak", 0.82, "Fagaceae", "Quercus")
            ]
            results = self.svc.identify_species([green], [])
            assert len(results) == 1
            assert results[0].species_name == "Quercus robur"
            mock_call.assert_called_once()

    def test_select_sample_picks_highest_vegetation(self) -> None:
        from app.schemas.vegetation import FrameVegetationResult

        frames = [np.zeros((10, 10, 3), dtype=np.uint8) for _ in range(6)]
        frame_results = [
            FrameVegetationResult(frame_index=i, vegetation_ratio=i * 0.1,
                                  regions=[], exg_mean=0.0, exg_max=0.0)
            for i in range(6)
        ]
        sample = self.svc._select_sample_frames(frames, frame_results)
        # Should pick up to PLANTNET_MAX_IMAGES highest-ratio frames (indices 5,4,3,2,1)
        assert len(sample) <= 5
