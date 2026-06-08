"""
tests/conftest.py
──────────────────
Shared pytest fixtures for the test suite.
"""

from __future__ import annotations

import io
import os
import tempfile
from collections.abc import Generator
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

# ── Point tests at a clean in-memory SQLite database ─────────────────────────
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp())
os.environ.setdefault("REPORTS_DIR", tempfile.mkdtemp())
os.environ.setdefault("PLANTNET_API_KEY", "")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEBUG", "false")

from app.db.database import get_session  # noqa: E402 (after env setup)
from app.main import app  # noqa: E402


# ── In-memory DB engine ───────────────────────────────────────────────────────

@pytest.fixture(name="engine", scope="session")
def engine_fixture():
    _engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(_engine)
    yield _engine
    SQLModel.metadata.drop_all(_engine)


@pytest.fixture(name="session")
def session_fixture(engine) -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session) -> Generator[TestClient, None, None]:
    def _get_session_override():
        yield session

    app.dependency_overrides[get_session] = _get_session_override
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    app.dependency_overrides.clear()


# ── Image / video helpers ─────────────────────────────────────────────────────

@pytest.fixture
def green_frame() -> np.ndarray:
    """A 480×640 BGR frame filled with vivid green (high ExG)."""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[:, :, 1] = 200   # G channel high
    frame[:, :, 0] = 30    # B low
    frame[:, :, 2] = 30    # R low
    return frame


@pytest.fixture
def grey_frame() -> np.ndarray:
    """A grey frame with no vegetation signal."""
    return np.full((480, 640, 3), 128, dtype=np.uint8)


@pytest.fixture
def sample_mp4(tmp_path: Path) -> Path:
    """Write a tiny valid 10-frame MP4 file using OpenCV."""
    video_path = tmp_path / "sample.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(video_path), fourcc, 10, (320, 240))
    for i in range(10):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        frame[:, :, 1] = 150   # green tint
        writer.write(frame)
    writer.release()
    return video_path


@pytest.fixture
def sample_video_bytes(sample_mp4: Path) -> bytes:
    return sample_mp4.read_bytes()
