"""Logging setup: readable console output plus a rotating file log.

Call :func:`setup_logging` once at startup. Calling it again is safe —
handlers are replaced, not stacked, so restarts in the same process
(tests, REPL poking) never double-print lines.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_LOG_BYTES = 5 * 1024 * 1024
LOG_BACKUPS = 3
_CONFIGURED = False


def setup_logging(level: str = "INFO", log_file: Path | None = None) -> None:
    """Configure root logging for the bot process."""
    global _CONFIGURED
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    root = logging.getLogger()
    root.setLevel(numeric_level)
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    if log_file is not None:
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                log_file,
                maxBytes=MAX_LOG_BYTES,
                backupCount=LOG_BACKUPS,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            root.addHandler(file_handler)
        except OSError:
            # A read-only disk should not stop the bot; console log remains.
            logging.getLogger(__name__).warning(
                "Could not open log file %s; continuing with console only",
                log_file,
            )

    # discord.py is chatty at INFO; keep its warnings but not its diary.
    discord_level = logging.DEBUG if numeric_level == logging.DEBUG else logging.WARNING
    logging.getLogger("discord").setLevel(discord_level)
    logging.getLogger("discord.http").setLevel(discord_level)
    _CONFIGURED = True


def is_configured() -> bool:
    """Whether :func:`setup_logging` has run in this process."""
    return _CONFIGURED
