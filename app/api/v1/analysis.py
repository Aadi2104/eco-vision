"""
app/api/v1/analysis.py
───────────────────────
All analysis-related REST endpoints.

POST   /api/v1/analysis/upload          – accept a video upload
POST   /api/v1/analysis/{id}/run        – trigger background analysis
GET    /api/v1/analysis/{id}            – fetch a single analysis result
GET    /api/v1/analysis                 – list all analyses (paginated)
GET    /api/v1/analysis/{id}/report     – download the generated PDF report
DELETE /api/v1/analysis/{id}            – delete an analysis record
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlmodel import Session

from app.core.constants import AnalysisStatus, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.core.exceptions import (
    AnalysisAlreadyRunningError,
    AnalysisNotFoundError,
    InvalidVideoError,
    OxyCarbonBaseError,
    VideoTooLargeError,
)
from app.core.logger import get_logger
from app.db.database import get_session
from app.schemas.analysis import (
    AnalysisListResponse,
    AnalysisResult,
    AnalysisSummary,
    RunAnalysisResponse,
    UploadResponse,
)
from app.services.analysis_service import AnalysisService
from app.services.video_service import VideoService
from app.tasks.analysis_tasks import run_analysis_task

logger = get_logger(__name__)
router = APIRouter(prefix="/analysis", tags=["Analysis"])


# ── Dependency ────────────────────────────────────────────────────────────────

def get_analysis_service(session: Session = Depends(get_session)) -> AnalysisService:
    return AnalysisService(session)


# ── Upload ────────────────────────────────────────────────────────────────────

@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a video for analysis",
)
async def upload_video(
    file: UploadFile,
    svc: AnalysisService = Depends(get_analysis_service),
) -> UploadResponse:
    """Accept a .mp4 / .mov / .avi file, store it safely, and create an Analysis record.

    Returns the `analysis_id` to be used in subsequent calls.
    """
    video_svc = VideoService()
    try:
        video_path = await video_svc.save_video(file)
    except (InvalidVideoError, VideoTooLargeError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.detail)
    except OxyCarbonBaseError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=exc.detail)

    analysis = svc.create_analysis(
        video_name=file.filename or video_path.name,
        video_path=video_path,
    )
    return UploadResponse(analysis_id=analysis.id, video_name=analysis.video_name)


# ── Run ───────────────────────────────────────────────────────────────────────

@router.post(
    "/{analysis_id}/run",
    response_model=RunAnalysisResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger analysis pipeline (runs in background)",
)
def run_analysis(
    analysis_id: str,
    background_tasks: BackgroundTasks,
    svc: AnalysisService = Depends(get_analysis_service),
) -> RunAnalysisResponse:
    """Queue the analysis pipeline as a background task.

    The request returns immediately with `202 Accepted`.
    Poll `GET /analysis/{id}` to check status.
    """
    try:
        analysis = svc.get_analysis(analysis_id)
    except AnalysisNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.detail)

    if analysis.status == AnalysisStatus.PROCESSING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Analysis is already running.",
        )
    if analysis.status == AnalysisStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Analysis already completed. Delete it and re-upload to rerun.",
        )

    background_tasks.add_task(run_analysis_task, analysis_id)
    logger.info("Analysis %s queued as background task.", analysis_id)

    return RunAnalysisResponse(
        analysis_id=analysis_id,
        status=AnalysisStatus.PENDING,
        message="Analysis queued. Poll GET /analysis/{id} for updates.",
    )


# ── Get single ────────────────────────────────────────────────────────────────

@router.get(
    "/{analysis_id}",
    response_model=AnalysisResult,
    summary="Retrieve a single analysis result",
)
def get_analysis(
    analysis_id: str,
    svc: AnalysisService = Depends(get_analysis_service),
) -> AnalysisResult:
    try:
        analysis = svc.get_analysis(analysis_id)
    except AnalysisNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.detail)

    return AnalysisResult.model_validate(analysis)


# ── List ──────────────────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=AnalysisListResponse,
    summary="List all analyses (paginated)",
)
def list_analyses(
    page: int = Query(default=1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    svc: AnalysisService = Depends(get_analysis_service),
) -> AnalysisListResponse:
    items, total = svc.list_analyses(page=page, page_size=page_size)
    return AnalysisListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[AnalysisSummary.model_validate(a) for a in items],
    )


# ── Download report ───────────────────────────────────────────────────────────

@router.get(
    "/{analysis_id}/report",
    summary="Download the generated PDF (or text) report",
)
def download_report(
    analysis_id: str,
    svc: AnalysisService = Depends(get_analysis_service),
) -> FileResponse:
    try:
        analysis = svc.get_analysis(analysis_id)
    except AnalysisNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.detail)

    if not analysis.report_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not yet generated. Run the analysis first.",
        )

    report_path = Path(analysis.report_path)
    if not report_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report file missing from disk.",
        )

    media_type = "application/pdf" if report_path.suffix == ".pdf" else "text/plain"
    return FileResponse(
        path=str(report_path),
        media_type=media_type,
        filename=report_path.name,
    )


# ── Delete ────────────────────────────────────────────────────────────────────

@router.delete(
    "/{analysis_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Delete an analysis record",
)
def delete_analysis(
    analysis_id: str,
    svc: AnalysisService = Depends(get_analysis_service),
):
    try:
        analysis = svc.get_analysis(analysis_id)
    except AnalysisNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.detail)

    if analysis.status == AnalysisStatus.PROCESSING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an analysis that is currently processing.",
        )

    svc._session.delete(analysis)
    svc._session.commit()
