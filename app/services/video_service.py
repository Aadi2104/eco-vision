"""
app/services/video_service.py
──────────────────────────────
Handles everything related to video files:
  - Saving an uploaded file safely to disk
  - Validating it with OpenCV
  - Extracting frames at a configurable FPS
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import (
    FileStorageError,
    FrameExtractionError,
    InvalidVideoError,
    VideoTooLargeError,
)
from app.core.logger import get_logger
from app.utils.file_utils import ensure_dir, get_file_size_mb, unique_filename
from app.utils.validators import validate_video_file

logger = get_logger(__name__)
_settings = get_settings()


class VideoService:
    """Encapsulates all video I/O operations."""

    def __init__(self) -> None:
        self._upload_dir = ensure_dir(_settings.upload_path)

    # ──────────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────────

    async def save_video(self, file: UploadFile) -> Path:
        """Validate and persist *file* to the uploads directory.

        Returns the absolute path of the saved file.
        Raises:
            InvalidVideoError   – wrong extension or MIME type
            VideoTooLargeError  – file exceeds MAX_UPLOAD_SIZE_MB
            FileStorageError    – I/O failure during write
        """
        validate_video_file(file)

        safe_name = unique_filename(file.filename or "upload.mp4")
        dest = self._upload_dir / safe_name

        logger.info("Saving uploaded video → %s", dest)
        try:
            chunk_size = 1024 * 1024   # 1 MB
            written = 0
            with dest.open("wb") as fh:
                while chunk := await file.read(chunk_size):
                    written += len(chunk)
                    if written > _settings.max_upload_bytes:
                        dest.unlink(missing_ok=True)
                        raise VideoTooLargeError(
                            f"Video exceeds the {_settings.MAX_UPLOAD_SIZE_MB} MB limit.",
                        )
                    fh.write(chunk)
        except (VideoTooLargeError, InvalidVideoError):
            raise
        except OSError as exc:
            raise FileStorageError(f"Failed to save video: {exc}") from exc

        size_mb = get_file_size_mb(dest)
        logger.info("Video saved (%.1f MB): %s", size_mb, dest)

        self.validate_video(dest)
        return dest

    def validate_video(self, path: Path) -> None:
        """Open the video with OpenCV to confirm it is readable.

        Raises InvalidVideoError if OpenCV cannot open it.
        """
        cap = cv2.VideoCapture(str(path))
        try:
            if not cap.isOpened():
                raise InvalidVideoError(
                    f"OpenCV cannot open '{path.name}'. The file may be corrupt."
                )
            ret, _ = cap.read()
            if not ret:
                raise InvalidVideoError(
                    f"OpenCV opened '{path.name}' but could not read the first frame."
                )
        finally:
            cap.release()

    def extract_frames(self, video_path: Path) -> list[np.ndarray]:
        """Sample frames from *video_path* at FRAME_EXTRACT_FPS.

        Returns a list of BGR NumPy arrays.
        Raises FrameExtractionError on failure.
        """
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise FrameExtractionError(f"Cannot open video for frame extraction: {video_path}")

        try:
            source_fps: float = cap.get(cv2.CAP_PROP_FPS) or 25.0
            total_frames: int = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            sample_every = max(1, int(round(source_fps / _settings.FRAME_EXTRACT_FPS)))

            logger.info(
                "Extracting frames: source_fps=%.1f, sample_every=%d, total_source_frames=%d",
                source_fps, sample_every, total_frames,
            )

            frames: list[np.ndarray] = []
            frame_idx = 0

            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                if frame_idx % sample_every == 0:
                    frames.append(frame)
                    if len(frames) >= _settings.MAX_FRAMES:
                        logger.info("Hit MAX_FRAMES cap (%d). Stopping early.", _settings.MAX_FRAMES)
                        break
                frame_idx += 1

        except Exception as exc:
            raise FrameExtractionError(f"Frame extraction failed: {exc}") from exc
        finally:
            cap.release()

        logger.info("Extracted %d frames from %s", len(frames), video_path.name)
        return frames
