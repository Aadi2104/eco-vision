"""
app/core/logger.py
──────────────────
Configures the application-wide logger.

Features:
  - Structured JSON output in production
  - Coloured human-readable output in development
  - Rotating file handler to avoid disk exhaustion
  - One call to `get_logger(__name__)` in every module
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ── JSON formatter (production) ──────────────────────────────────────────────

class JsonFormatter(logging.Formatter):
    """Emit each log record as a single-line JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "funcName": record.funcName,
            "lineno": record.lineno,
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


# ── Plain formatter (development) ────────────────────────────────────────────

_COLOURS: dict[str, str] = {
    "DEBUG": "\033[36m",     # cyan
    "INFO": "\033[32m",      # green
    "WARNING": "\033[33m",   # yellow
    "ERROR": "\033[31m",     # red
    "CRITICAL": "\033[35m",  # magenta
}
_RESET = "\033[0m"


class ColourFormatter(logging.Formatter):
    """Coloured console formatter for development environments."""

    FORMAT = "%(asctime)s │ %(levelname)-8s │ %(name)s:%(lineno)d │ %(message)s"

    def format(self, record: logging.LogRecord) -> str:
        colour = _COLOURS.get(record.levelname, "")
        record.levelname = f"{colour}{record.levelname}{_RESET}"
        return super().format(record)


# ── Root setup ────────────────────────────────────────────────────────────────

def configure_logging(level: str = "INFO", log_file: str | None = None, *, json_logs: bool = False) -> None:
    """Call once at application startup (in main.py lifespan)."""
    root = logging.getLogger()
    root.setLevel(level.upper())

    # Remove any handlers added by libraries before we configure
    root.handlers.clear()

    # ── Console handler ──────────────────────────────────────────────────────
    console_handler = logging.StreamHandler(sys.stdout)
    if json_logs:
        console_handler.setFormatter(JsonFormatter())
    else:
        console_handler.setFormatter(ColourFormatter(ColourFormatter.FORMAT, datefmt="%Y-%m-%d %H:%M:%S"))
    root.addHandler(console_handler)

    # ── File handler (optional) ───────────────────────────────────────────────
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=10 * 1024 * 1024,   # 10 MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(JsonFormatter())
        root.addHandler(file_handler)

    # Silence noisy third-party loggers
    for noisy in ("multipart", "httpx", "httpcore", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger.  Usage:  logger = get_logger(__name__)"""
    return logging.getLogger(name)
