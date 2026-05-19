"""Session lifecycle helpers (file paths under .claude/sessions/)."""
from __future__ import annotations

from pathlib import Path


def session_dir(working_dir: str | Path) -> Path:
    d = Path(working_dir) / ".claude" / "sessions"
    d.mkdir(parents=True, exist_ok=True)
    return d


def logs_dir(working_dir: str | Path) -> Path:
    d = Path(working_dir) / ".claude" / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def session_log_path(working_dir: str | Path, session_id: str) -> Path:
    return session_dir(working_dir) / f"{session_id}.jsonl"


def tool_log_path(working_dir: str | Path, session_id: str) -> Path:
    return logs_dir(working_dir) / f"{session_id}_tools.jsonl"


def audit_log_path(working_dir: str | Path, session_id: str) -> Path:
    return logs_dir(working_dir) / f"{session_id}_audit.jsonl"


def cost_log_path(working_dir: str | Path, session_id: str) -> Path:
    return logs_dir(working_dir) / f"{session_id}_cost.jsonl"
