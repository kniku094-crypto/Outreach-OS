"""Structured logging setup."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path


class JsonFormatter(logging.Formatter):
    """Format log records as JSON lines."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=True)


def setup_logging(log_dir: Path, debug: bool = False) -> logging.Logger:
    """Configure application logging and return the root logger."""

    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("outreach_os")
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    logger.handlers.clear()

    handler = logging.FileHandler(log_dir / "outreach_os.log", encoding="utf-8")
    handler.setFormatter(JsonFormatter())
    handler.setLevel(logging.DEBUG if debug else logging.INFO)
    logger.addHandler(handler)
    logger.propagate = False
    return logger
