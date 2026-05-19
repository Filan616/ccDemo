"""Process-level configuration loader. Reads .env if present."""
from __future__ import annotations

import os
from pathlib import Path


def load_env(start: Path | None = None) -> None:
    """Best-effort .env loader. Silent if python-dotenv missing or no file."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    cwd = Path(start or Path.cwd())
    for candidate in [cwd / ".env", cwd.parent / ".env"]:
        if candidate.exists():
            load_dotenv(candidate)
            return


def get_env(key: str, default: str | None = None) -> str | None:
    return os.getenv(key, default)
