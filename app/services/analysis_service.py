"""
app/services/analysis_service.py
──────────────────────────────────
Orchestrates the complete analysis pipeline.

Responsibilities:
  - Create and update Analysis DB records
  - Coordinate VideoService → VegetationService → PlantNetService → OxygenService → ReportService
  - Handle partial failures gracefully (mark analysis as FAILED, store error)
  - Provide CRUD helpers for the API layer
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sqlmodel import Session, select

from app.core.constants import AnalysisStatus
from app.core.exceptions import (
    AnalysisAlreadyRunningError,
    AnalysisNotFoundError,
    AnalysisPipelineError,
)
from app.core.logger import get_logger
from app.db.models import Analysis, SpeciesDetection
from app.services.oxygen_service import OxygenService
from app.services.plantnet_service import PlantNetService
from app.services.report_service import ReportService
from app.services.vegetation_service import VegetationService
from app.services.video_service import VideoService

logger = get_logger(__name__)


class AnalysisService:
    """High-level orchestrator.  Instantiated per-request via DI."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._video_svc = VideoService()
        self._veg_svc = VegetationService()
        self._plantnet_svc = PlantNetService()
        self._oxygen_svc = OxygenService()
        self._report_svc = ReportService()

    # ──────────────────────────────────────────────────────────────────────────
    # CRUD helpers
    # ──────────────────────────────────────────────────────────────────────────

    def create_analysis(self, video_name: str, video_path: Path) -> Analysis:
        analysis = Analysis(
            video_name=video_name,
            video_path=str(video_path),
            status=AnalysisStatus.PENDING,
        )
        self._session.add(analysis)
        self._session.commit()
        self._session.refresh(analysis)
        logger.info("Created Analysis %s for '%s'", analysis.id, video_name)
        return analysis

    def get_analysis(self, analysis_id: str) -> Analysis:
        analysis = self._session.get(Analysis, analysis_id)
        if not analysis:
            raise AnalysisNotFoundError(f"Analysis '{analysis_id}' not found.")
        return analysis

    def list_analyses(self, page: int = 1, page_size: int = 20) -> tuple[list[Analysis], int]:
        offset = (page - 1) * page_size
        stmt = select(Analysis).order_by(Analysis.created_at.desc()).offset(offset).limit(page_size)
        items = list(self._session.exec(stmt).all())
        count_stmt = select(Analysis)
        total = len(list(self._session.exec(count_stmt).all()))
        return items, total

    # ──────────────────────────────────────────────────────────────────────────
    # Pipeline
    # ──────────────────────────────────────────────────────────────────────────

    def run_pipeline(self, analysis_id: str) -> None:
        """Execute the full analysis pipeline synchronously.

        This method is called from a BackgroundTask so it must NOT be async.
        """
        # Fetch a fresh session-bound instance of the analysis
        analysis = self._session.get(Analysis, analysis_id)
        if not analysis:
            logger.error("run_pipeline called with unknown analysis_id=%s", analysis_id)
            return

        if analysis.status == AnalysisStatus.PROCESSING:
            raise AnalysisAlreadyRunningError(
                f"Analysis {analysis_id} is already running."
            )

        self._update_status(analysis, AnalysisStatus.PROCESSING)

        try:
            self._execute_pipeline(analysis)
        except Exception as exc:
            logger.exception("Pipeline failed for analysis %s: %s", analysis_id, exc)
            self._mark_failed(analysis, str(exc))
            raise AnalysisPipelineError(str(exc)) from exc

    def _execute_pipeline(self, analysis: Analysis) -> None:
        logger.info("▶ Starting pipeline for analysis %s", analysis.id)

        # ── Step 1: Load video and extract frames ─────────────────────────
        video_path = Path(analysis.video_path)  # type: ignore[arg-type]
        logger.info("Step 1/6: Extracting frames …")
        frames: list[np.ndarray] = self._video_svc.extract_frames(video_path)

        if not frames:
            raise AnalysisPipelineError("No frames extracted from video.")

        # ── Step 2: Vegetation detection ──────────────────────────────────
        logger.info("Step 2/6: Detecting vegetation (%d frames) …", len(frames))
        veg_result = self._veg_svc.analyse_frames(frames)

        # ── Step 3: Species identification ────────────────────────────────
        logger.info("Step 3/6: Identifying species via PlantNet …")
        species_list = self._plantnet_svc.identify_species(
            frames, veg_result.frame_results
        )

        # ── Step 4: Environmental estimates ───────────────────────────────
        logger.info("Step 4/6: Computing environment estimates …")
        env = self._oxygen_svc.compute_all(
            vegetation_percentage=veg_result.vegetation_percentage,
            estimated_tree_regions=veg_result.estimated_tree_regions,
        )

        # ── Step 5: Persist results ───────────────────────────────────────
        logger.info("Step 5/6: Persisting results …")
        analysis.vegetation_percentage = veg_result.vegetation_percentage
        analysis.estimated_tree_regions = veg_result.estimated_tree_regions
        analysis.oxygen_estimate_g_per_hour = env.oxygen_g_per_hour
        analysis.co2_estimate_kg_per_year = env.co2_kg_per_year
        analysis.environment_score = env.environment_score
        analysis.frames_processed = veg_result.total_frames
        analysis.status = AnalysisStatus.COMPLETED
        analysis.updated_at = datetime.now(tz=timezone.utc)
        self._session.add(analysis)

        # Persist species detections
        for sp in species_list:
            detection = SpeciesDetection(
                analysis_id=analysis.id,
                species_name=sp.species_name,
                common_name=sp.common_name,
                confidence_score=sp.confidence_score,
                family=sp.family,
                genus=sp.genus,
            )
            self._session.add(detection)

        self._session.commit()
        self._session.refresh(analysis)

        # ── Step 6: Generate report ───────────────────────────────────────
        logger.info("Step 6/6: Generating report …")
        species_db = list(
            self._session.exec(
                select(SpeciesDetection).where(SpeciesDetection.analysis_id == analysis.id)
            ).all()
        )
        try:
            report_data = self._report_svc.generate_summary(analysis, species_db)
            report_path = self._report_svc.generate_pdf_report(report_data)
            analysis.report_path = str(report_path)
            analysis.updated_at = datetime.now(tz=timezone.utc)
            self._session.add(analysis)
            self._session.commit()
        except Exception as exc:
            # Report failure is non-fatal: we log it but keep the analysis as COMPLETED
            logger.warning("Report generation failed (non-fatal): %s", exc)

        logger.info("✔ Pipeline completed for analysis %s", analysis.id)

    # ──────────────────────────────────────────────────────────────────────────
    # Internal state helpers
    # ──────────────────────────────────────────────────────────────────────────

    def _update_status(self, analysis: Analysis, status: str) -> None:
        analysis.status = status
        analysis.updated_at = datetime.now(tz=timezone.utc)
        self._session.add(analysis)
        self._session.commit()

    def _mark_failed(self, analysis: Analysis, error_message: str) -> None:
        analysis.status = AnalysisStatus.FAILED
        analysis.error_message = error_message[:1000]
        analysis.updated_at = datetime.now(tz=timezone.utc)
        self._session.add(analysis)
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()
