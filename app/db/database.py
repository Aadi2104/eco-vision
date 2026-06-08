"""
app/db/database.py
──────────────────
Database engine, session factory, and FastAPI dependency.

We use SQLModel on top of SQLAlchemy with a synchronous SQLite engine.
For a future migration to PostgreSQL, only DATABASE_URL needs to change.
"""

from __future__ import annotations

from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from app.core.config import get_settings
from app.core.logger import get_logger

logger = get_logger(__name__)

_settings = get_settings()

# ── Engine ────────────────────────────────────────────────────────────────────
# `check_same_thread=False` is required for SQLite when used with FastAPI's
# async request handling (multiple threads may share the same connection).
_connect_args: dict = {}
if _settings.DATABASE_URL.startswith("sqlite"):
    _connect_args["check_same_thread"] = False

engine = create_engine(
    _settings.DATABASE_URL,
    connect_args=_connect_args,
    echo=_settings.DEBUG,          # prints SQL in debug mode
)


def create_db_and_tables() -> None:
    """Create all tables defined in SQLModel metadata.

    Called once during application startup (lifespan).
    Safe to call repeatedly — it's idempotent (CREATE TABLE IF NOT EXISTS).
    """
    logger.info("Initialising database schema …")
    SQLModel.metadata.create_all(engine)
    logger.info("Database schema ready.")


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session.

    Usage in a route:
        def my_route(session: Session = Depends(get_session)):
            ...
    """
    with Session(engine) as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise
