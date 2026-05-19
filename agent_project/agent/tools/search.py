"""search_files: literal/regex search across the workspace."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from agent.core.state import AgentState
from agent.tools.base import AgentTool
from agent.tools.fs import EXCLUDED_DIRS
from agent.utils.paths import ensure_inside

MAX_MATCHES = 200
MAX_FILES_SCANNED = 5000


async def _search_files(input: dict[str, Any], state: AgentState) -> str:
    pattern = input["pattern"]
    base = ensure_inside(input.get("path", "."), state.working_dir)
    flags = re.MULTILINE
    if input.get("ignore_case"):
        flags |= re.IGNORECASE
    is_regex = bool(input.get("regex", False))
    if is_regex:
        try:
            rx = re.compile(pattern, flags)
        except re.error as exc:
            return f"ERROR: invalid regex: {exc}"
    else:
        rx = re.compile(re.escape(pattern), flags)

    file_glob = input.get("file_pattern", "*")
    matches: list[str] = []
    scanned = 0
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        for name in files:
            scanned += 1
            if scanned > MAX_FILES_SCANNED:
                matches.append("[truncated: scanned-file cap hit]")
                return "\n".join(matches)
            if not _matches_glob(name, file_glob):
                continue
            p = Path(root) / name
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:  # noqa: BLE001
                continue
            for m in rx.finditer(text):
                line_no = text.count("\n", 0, m.start()) + 1
                line_start = text.rfind("\n", 0, m.start()) + 1
                line_end = text.find("\n", m.end())
                if line_end == -1:
                    line_end = len(text)
                line = text[line_start:line_end][:200]
                rel = p.relative_to(base)
                matches.append(f"{rel}:{line_no}:{line}")
                if len(matches) >= MAX_MATCHES:
                    matches.append("[truncated: match cap hit]")
                    return "\n".join(matches)
    return "\n".join(matches) if matches else "(no matches)"


def _matches_glob(name: str, pattern: str) -> bool:
    import fnmatch

    return fnmatch.fnmatch(name, pattern)


SEARCH_FILES = AgentTool(
    name="search_files",
    description="grep-like search across the workspace. Supports regex and file_pattern filter.",
    input_schema={
        "type": "object",
        "properties": {
            "pattern": {"type": "string"},
            "path": {"type": "string", "default": "."},
            "regex": {"type": "boolean", "default": False},
            "ignore_case": {"type": "boolean", "default": False},
            "file_pattern": {"type": "string", "default": "*"},
        },
        "required": ["pattern"],
    },
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_search_files,
)
