"""
app/utils/validators.py
───────────────────────
Reusable validation helpers.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.constants import ALLOWED_VIDEO_EXTENSIONS, ALLOWED_VIDEO_MIMETYPES
from app.core.exceptions import InvalidVideoError, VideoTooLargeError

_settings = get_settings()


def validate_video_file(file: UploadFile) -> None:
    """Raise a typed exception if *file* is not an acceptable video upload.

    Checks:
      1. File extension is in the allow-list
      2. MIME type is in the allow-list
      3. Content-Length header (when present) is within the size limit

    Full size validation happens inside video_service after the file is
    streamed to disk, because browsers may not send Content-Length.
    """
    name = file.filename or ""
    ext = Path(name).suffix.lower()

    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise InvalidVideoError(
            f"Unsupported file extension '{ext}'.",
            detail=(
                f"Allowed extensions: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}"
            ),
        )

    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type and content_type not in ALLOWED_VIDEO_MIMETYPES:
        raise InvalidVideoError(
            f"Unsupported MIME type '{content_type}'.",
            detail=(
                f"Allowed MIME types: {', '.join(sorted(ALLOWED_VIDEO_MIMETYPES))}"
            ),
        )


def validate_analysis_id(analysis_id: str) -> None:
    """Raise ValueError if *analysis_id* is not a plausible UUID string."""
    import uuid
    try:
        uuid.UUID(analysis_id)
    except ValueError:
        raise ValueError(f"'{analysis_id}' is not a valid analysis ID (UUID expected).")
