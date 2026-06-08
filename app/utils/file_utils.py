"""
app/utils/file_utils.py
───────────────────────
File-system helpers used across services.
"""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from app.core.logger import get_logger

logger = get_logger(__name__)


def ensure_dir(path: Path) -> Path:
    """Create *path* (and parents) if it doesn't exist. Return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def unique_filename(original_name: str) -> str:
    """Prepend a UUID4 to the original filename to guarantee uniqueness.

    Example: "my video.mp4" → "3f2e1a4b-...-my_video.mp4"
    """
    stem = Path(original_name).stem.replace(" ", "_")
    suffix = Path(original_name).suffix.lower()
    return f"{uuid.uuid4()}_{stem}{suffix}"


def safe_delete(path: Path) -> None:
    """Delete a file or directory tree; silently ignore if it doesn't exist."""
    try:
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    except OSError as exc:
        logger.warning("Could not delete %s: %s", path, exc)


def get_file_size_mb(path: Path) -> float:
    """Return file size in megabytes."""
    return path.stat().st_size / (1024 * 1024)
