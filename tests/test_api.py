"""
tests/test_api.py
──────────────────
Integration tests for the Analysis REST API.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


# ─────────────────────────────────────────────────────────────────────────────
# Health
# ─────────────────────────────────────────────────────────────────────────────

class TestHealth:
    def test_liveness(self, client: TestClient) -> None:
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert "version" in body

    def test_readiness(self, client: TestClient) -> None:
        resp = client.get("/api/v1/health/ready")
        assert resp.status_code == 200
        assert resp.json()["database"] == "ok"


# ─────────────────────────────────────────────────────────────────────────────
# Upload
# ─────────────────────────────────────────────────────────────────────────────

class TestUpload:
    def test_upload_valid_mp4(self, client: TestClient, sample_video_bytes: bytes) -> None:
        resp = client.post(
            "/api/v1/analysis/upload",
            files={"file": ("test_video.mp4", io.BytesIO(sample_video_bytes), "video/mp4")},
        )
        assert resp.status_code == 201
        body = resp.json()
        assert "analysis_id" in body
        assert body["video_name"] == "test_video.mp4"

    def test_upload_invalid_extension(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/analysis/upload",
            files={"file": ("document.pdf", io.BytesIO(b"fake"), "application/pdf")},
        )
        assert resp.status_code == 422

    def test_upload_missing_file(self, client: TestClient) -> None:
        resp = client.post("/api/v1/analysis/upload")
        assert resp.status_code == 422


# ─────────────────────────────────────────────────────────────────────────────
# Run analysis
# ─────────────────────────────────────────────────────────────────────────────

class TestRunAnalysis:
    def _upload(self, client: TestClient, sample_video_bytes: bytes) -> str:
        resp = client.post(
            "/api/v1/analysis/upload",
            files={"file": ("run_test.mp4", io.BytesIO(sample_video_bytes), "video/mp4")},
        )
        assert resp.status_code == 201
        return resp.json()["analysis_id"]

    def test_run_returns_202(self, client: TestClient, sample_video_bytes: bytes) -> None:
        aid = self._upload(client, sample_video_bytes)
        resp = client.post(f"/api/v1/analysis/{aid}/run")
        assert resp.status_code == 202
        assert resp.json()["analysis_id"] == aid

    def test_run_unknown_id_returns_404(self, client: TestClient) -> None:
        resp = client.post("/api/v1/analysis/00000000-0000-0000-0000-000000000000/run")
        assert resp.status_code == 404

    def test_run_duplicate_triggers_409(self, client: TestClient, sample_video_bytes: bytes, session) -> None:
        """Running a completed analysis should return 409."""
        aid = self._upload(client, sample_video_bytes)
        # First run — accepted
        r1 = client.post(f"/api/v1/analysis/{aid}/run")
        assert r1.status_code == 202
        # Simulate the background task completing by updating via the test session
        from app.core.constants import AnalysisStatus
        from app.db.models import Analysis
        a = session.get(Analysis, aid)
        if a:
            a.status = AnalysisStatus.COMPLETED
            session.add(a)
            session.commit()
        # Second run should conflict
        r2 = client.post(f"/api/v1/analysis/{aid}/run")
        assert r2.status_code == 409


# ─────────────────────────────────────────────────────────────────────────────
# Get / list analysis
# ─────────────────────────────────────────────────────────────────────────────

class TestGetAnalysis:
    def test_get_existing(self, client: TestClient, sample_video_bytes: bytes) -> None:
        resp = client.post(
            "/api/v1/analysis/upload",
            files={"file": ("get_test.mp4", io.BytesIO(sample_video_bytes), "video/mp4")},
        )
        aid = resp.json()["analysis_id"]
        get_resp = client.get(f"/api/v1/analysis/{aid}")
        assert get_resp.status_code == 200
        body = get_resp.json()
        assert body["id"] == aid
        assert body["status"] in ("pending", "processing", "completed", "failed")

    def test_get_nonexistent_returns_404(self, client: TestClient) -> None:
        resp = client.get("/api/v1/analysis/00000000-0000-0000-0000-000000000000")
        assert resp.status_code == 404

    def test_list_returns_paginated(self, client: TestClient, sample_video_bytes: bytes) -> None:
        # Upload two videos
        for i in range(2):
            client.post(
                "/api/v1/analysis/upload",
                files={"file": (f"list_test_{i}.mp4", io.BytesIO(sample_video_bytes), "video/mp4")},
            )
        resp = client.get("/api/v1/analysis?page=1&page_size=10")
        assert resp.status_code == 200
        body = resp.json()
        assert "total" in body
        assert "items" in body
        assert isinstance(body["items"], list)

    def test_report_not_ready_returns_404(self, client: TestClient, sample_video_bytes: bytes) -> None:
        resp = client.post(
            "/api/v1/analysis/upload",
            files={"file": ("report_test.mp4", io.BytesIO(sample_video_bytes), "video/mp4")},
        )
        aid = resp.json()["analysis_id"]
        report_resp = client.get(f"/api/v1/analysis/{aid}/report")
        assert report_resp.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# Delete
# ─────────────────────────────────────────────────────────────────────────────

class TestDeleteAnalysis:
    def test_delete_existing(self, client: TestClient, sample_video_bytes: bytes) -> None:
        resp = client.post(
            "/api/v1/analysis/upload",
            files={"file": ("del_test.mp4", io.BytesIO(sample_video_bytes), "video/mp4")},
        )
        aid = resp.json()["analysis_id"]
        del_resp = client.delete(f"/api/v1/analysis/{aid}")
        assert del_resp.status_code == 204
        # Verify gone
        get_resp = client.get(f"/api/v1/analysis/{aid}")
        assert get_resp.status_code == 404

    def test_delete_nonexistent_returns_404(self, client: TestClient) -> None:
        resp = client.delete("/api/v1/analysis/00000000-0000-0000-0000-000000000000")
        assert resp.status_code == 404
