"""Logging configuration and interaction audit trail.

Two outputs are produced in the ``logs/`` folder (created on demand):

  * ``pawpal.log``          — structured debug/info log via Python logging
  * ``interactions.jsonl``  — one JSON object per user interaction (audit trail)

The JSONL trail is the source of truth for the reliability harness and gives
the project the "track what it does" requirement in a verifiable way.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .config import LOGS_DIR

LOGGER_NAME = "pawpal.careadvisor"


def _interactions_file() -> Path:
    """Path to the JSONL audit trail (computed lazily so tests can redirect it)."""
    return LOGS_DIR / "interactions.jsonl"


def setup_logging(log_dir: Path = LOGS_DIR) -> logging.Logger:
    """Return (creating if needed) the package logger with a file handler."""
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    file_handler = logging.FileHandler(log_dir / "pawpal.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger


# Module-level logger, configured once on import.
logger = setup_logging()


def log_interaction(entry: dict) -> None:
    """Append one interaction to the JSONL audit trail and the log file."""
    entry = dict(entry)
    entry.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    target = _interactions_file()
    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:  # never let logging break the app
        logger.warning("Could not write interaction log: %s", exc)
    logger.info("interaction: %s", json.dumps(entry, ensure_ascii=False))


def read_interactions() -> list[dict]:
    """Read the JSONL audit trail into a list of dicts (newest last)."""
    target = _interactions_file()
    if not target.exists():
        return []
    entries: list[dict] = []
    with open(target, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return entries
