"""Consistent logging for the check-in automation.

Logs go to the console and to a rotating file. The helpers in this module
never log employee names, email addresses, or message contents on purpose:
those belong in the local data files, not in application logs.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOG_DIR = PROJECT_ROOT / "data" / "logs"
LOG_FORMAT = "%(asctime)s %(levelname)-7s %(name)s %(message)s"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%S%z"

_configured: set[str] = set()


def _level_from(value: str | int | None) -> int:
    if isinstance(value, int):
        return value
    text = (value or os.getenv("CHECKIN_LOG_LEVEL") or "INFO").upper()
    return getattr(logging, text, logging.INFO)


def configure_logging(
    component: str,
    log_dir: str | Path | None = None,
    level: str | int | None = None,
) -> logging.Logger:
    """Return a logger that writes to the console and ``automation.log``.

    Calling this more than once for the same component is safe; handlers are
    only added the first time.
    """
    logger = logging.getLogger(f"checkin.{component}")
    if component in _configured:
        return logger

    logger.setLevel(_level_from(level))
    logger.propagate = False

    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    directory = Path(log_dir) if log_dir else DEFAULT_LOG_DIR
    try:
        directory.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            directory / "automation.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError as exc:  # A read-only folder must not stop the automation.
        logger.warning("File logging disabled (%s)", exc)

    _configured.add(component)
    return logger


def reset_logging() -> None:
    """Close and remove check-in log handlers (used by tests)."""
    for component in list(_configured):
        logger = logging.getLogger(f"checkin.{component}")
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
        _configured.discard(component)
