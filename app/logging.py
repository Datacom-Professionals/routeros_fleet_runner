"""Structured, secret-conscious logging configuration."""

from __future__ import annotations

import json
import logging
import logging.handlers
from datetime import datetime, timezone
from pathlib import Path


class JsonFormatter(logging.Formatter):
    """Emit one machine-readable JSON object per log record."""

    def format(self, record: logging.LogRecord) -> str:
        data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in ("job_id", "target_id", "inventory_id", "event"):
            if hasattr(record, key):
                data[key] = getattr(record, key)
        if record.exc_info:
            data["exception_type"] = record.exc_info[0].__name__
        return json.dumps(data, ensure_ascii=False)


def configure_logging(log_dir: Path, level: str, process_name: str = "application") -> None:
    """Configure console and rotating process/error logs."""
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = JsonFormatter()
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level.upper())

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    process = logging.handlers.RotatingFileHandler(
        log_dir / f"{process_name}.log", maxBytes=10_000_000, backupCount=10
    )
    process.setFormatter(formatter)
    root.addHandler(process)

    errors = logging.handlers.RotatingFileHandler(
        log_dir / "error.log", maxBytes=10_000_000, backupCount=10
    )
    errors.setLevel(logging.ERROR)
    errors.setFormatter(formatter)
    root.addHandler(errors)
