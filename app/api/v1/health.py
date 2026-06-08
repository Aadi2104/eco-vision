"""
app/api/v1/health.py
─────────────────────
Health-check and readiness endpoints.

GET /api/v1/health        – liveness probe (always 200 if the process is up)
GET /api/v1/health/ready  – readiness probe (checks DB connectivity)
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlmodel import Session, text

from app.core.config import get_settings
from app.db.database import get_session

router = APIRouter(prefix="/health", tags=["Health"])
_settings = get_settings()


@router.get("", summary="Liveness probe")
def health_check() -> dict:
    return {
        "status": "ok",
        "app": _settings.APP_NAME,
        "version": _settings.APP_VERSION,
        "env": _settings.APP_ENV,
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
    }


@router.get("/ready", summary="Readiness probe — verifies DB connectivity")
def readiness_check(session: Session = Depends(get_session)) -> dict:
    try:
        session.exec(text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:  # pragma: no cover
        db_status = f"error: {exc}"

    return {
        "status": "ready" if db_status == "ok" else "degraded",
        "database": db_status,
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
    }
