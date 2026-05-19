"""Thin structured-logging wrapper. JSONL writes go to .claude/logs/."""
from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _level() -> int:
    name = os.getenv("AGENT_LOG_LEVEL", "info").upper()
    return getattr(logging, name, logging.INFO)


_LOGGER: logging.Logger | None = None


def get_logger(name: str = "agent") -> logging.Logger:
    global _LOGGER
    if _LOGGER is None:
        logger = logging.getLogger(name)
        logger.setLevel(_level())
        if not logger.handlers:
            handler = logging.StreamHandler(stream=sys.stderr)
            handler.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
            logger.addHandler(handler)
        _LOGGER = logger
    return _LOGGER


def jsonl_append(path: str | Path, record: dict[str, Any]) -> None:
    """Append a single JSON line to `path`, creating parent dirs as needed."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    record = {"timestamp": datetime.now(timezone.utc).isoformat(), **record}
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
