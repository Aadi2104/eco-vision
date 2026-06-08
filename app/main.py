"""
app/main.py
────────────
FastAPI application factory.

Responsibilities:
  - Create the FastAPI app instance
  - Register routers
  - Register global exception handlers
  - Run startup / shutdown tasks via lifespan
  - Configure logging and CORS
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import analysis, health
from app.core.config import get_settings
from app.core.constants import API_V1_PREFIX
from app.core.exceptions import (
    AnalysisNotFoundError,
    InvalidVideoError,
    OxyCarbonBaseError,
    PlantNetAPIError,
    VideoTooLargeError,
)
from app.core.logger import configure_logging, get_logger
from app.db.database import create_db_and_tables
from app.utils.file_utils import ensure_dir

_settings = get_settings()
logger = get_logger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Run startup tasks before yielding, teardown after."""
    configure_logging(
        level=_settings.LOG_LEVEL,
        log_file=_settings.LOG_FILE if not _settings.DEBUG else None,
        json_logs=_settings.is_production,
    )
    logger.info("Starting %s v%s [%s]", _settings.APP_NAME, _settings.APP_VERSION, _settings.APP_ENV)

    # Ensure storage directories exist
    ensure_dir(_settings.upload_path)
    ensure_dir(_settings.reports_path)

    # Initialise database schema
    create_db_and_tables()

    logger.info("Application startup complete. Listening on %s:%d", _settings.HOST, _settings.PORT)
    yield
    logger.info("Application shutdown.")


# ── App factory ───────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title=_settings.APP_NAME,
        version=_settings.APP_VERSION,
        description=(
            "Environmental analysis platform that processes video to detect vegetation, "
            "identify plant species, and estimate oxygen / CO₂ metrics."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────────────────────────
    origins = ["*"] if _settings.DEBUG else ["http://localhost:8501"]  # Streamlit default
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(health.router, prefix=API_V1_PREFIX)
    app.include_router(analysis.router, prefix=API_V1_PREFIX)

    # ── Exception handlers ────────────────────────────────────────────────────
    _register_exception_handlers(app)

    return app


def _register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(AnalysisNotFoundError)
    async def analysis_not_found_handler(request: Request, exc: AnalysisNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": exc.detail})

    @app.exception_handler(InvalidVideoError)
    async def invalid_video_handler(request: Request, exc: InvalidVideoError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={"detail": exc.detail})

    @app.exception_handler(VideoTooLargeError)
    async def video_too_large_handler(request: Request, exc: VideoTooLargeError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, content={"detail": exc.detail})

    @app.exception_handler(PlantNetAPIError)
    async def plantnet_handler(request: Request, exc: PlantNetAPIError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_502_BAD_GATEWAY, content={"detail": exc.detail})

    @app.exception_handler(OxyCarbonBaseError)
    async def base_error_handler(request: Request, exc: OxyCarbonBaseError) -> JSONResponse:
        logger.error("Unhandled domain error: %s", exc)
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"detail": exc.detail})

    @app.exception_handler(Exception)
    async def generic_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unexpected error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected error occurred. Please try again."},
        )


# ── Root endpoint ─────────────────────────────────────────────────────────────
app = create_app()


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "app": _settings.APP_NAME,
        "version": _settings.APP_VERSION,
        "docs": "/docs",
        "health": f"{API_V1_PREFIX}/health",
    }


# ── Dev runner ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=_settings.HOST,
        port=_settings.PORT,
        reload=_settings.DEBUG,
        log_level=_settings.LOG_LEVEL.lower(),
    )
