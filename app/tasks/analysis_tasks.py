"""
app/tasks/analysis_tasks.py
────────────────────────────
Thin wrappers that FastAPI BackgroundTasks calls.

Keeping tasks in a dedicated module means the API layer stays clean and
the task logic can be tested independently.
"""

from __future__ import annotations

from sqlmodel import Session

from app.core.logger import get_logger
from app.db.database import engine
from app.services.analysis_service import AnalysisService

logger = get_logger(__name__)


def run_analysis_task(analysis_id: str) -> None:
    """Entry-point called by FastAPI BackgroundTasks.

    Opens its own DB session (background threads cannot share the
    request-scoped session) and runs the full pipeline.
    """
    logger.info("Background task started for analysis_id=%s", analysis_id)
    try:
        with Session(engine) as session:
            svc = AnalysisService(session)
            svc.run_pipeline(analysis_id)
    except Exception as exc:
        # Already handled + logged inside run_pipeline; swallow here so the
        # background worker thread doesn't crash.
        logger.error("Background task failed for analysis_id=%s: %s", analysis_id, exc)
    logger.info("Background task finished for analysis_id=%s", analysis_id)
