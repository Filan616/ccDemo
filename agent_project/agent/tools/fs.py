"""File-system tools: read_file, write_file, list_dir, glob_files."""
from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Any

from agent.core.state import AgentState
from agent.tools.base import AgentTool
from agent.utils.paths import assert_not_sensitive, ensure_inside

EXCLUDED_DIRS: frozenset[str] = frozenset(
    {".git", ".venv", "__pycache__", "node_modules", "dist", "build", ".mypy_cache",
     ".pytest_cache", ".ruff_cache"}
)


async def _read_file(input: dict[str, Any], state: AgentState) -> str:
    path = input["path"]
    offset = int(input.get("offset", 0))
    limit = int(input.get("limit", 2000))
    p = ensure_inside(path, state.working_dir)
    assert_not_sensitive(p)
    if not p.exists():
        return f"ERROR: file not found: {p}"
    if p.is_dir():
        return f"ERROR: path is a directory: {p}"
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        return f"ERROR: could not read {p}: {exc}"
    lines = text.splitlines()
    selected = lines[offset : offset + limit]
    header = f"# {p} (lines {offset+1}-{offset+len(selected)} / {len(lines)})\n"
    return header + "\n".join(selected)


async def _write_file(input: dict[str, Any], state: AgentState) -> str:
    path = input["path"]
    content = input["content"]
    p = ensure_inside(path, state.working_dir)
    assert_not_sensitive(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    existed = p.exists()
    p.write_text(content, encoding="utf-8")
    return f"{'updated' if existed else 'created'}: {p} ({len(content)} bytes)"


async def _list_dir(input: dict[str, Any], state: AgentState) -> str:
    path = input.get("path", ".")
    p = ensure_inside(path, state.working_dir)
    if not p.is_dir():
        return f"ERROR: not a directory: {p}"
    entries: list[str] = []
    for child in sorted(p.iterdir(), key=lambda c: (not c.is_dir(), c.name)):
        if child.name in EXCLUDED_DIRS:
            continue
        suffix = "/" if child.is_dir() else ""
        try:
            size = child.stat().st_size if child.is_file() else 0
        except OSError:
            size = 0
        entries.append(f"{child.name}{suffix}\t{size}B")
    return f"# {p}\n" + "\n".join(entries)


async def _glob_files(input: dict[str, Any], state: AgentState) -> str:
    pattern = input["pattern"]
    base = ensure_inside(input.get("path", "."), state.working_dir)
    matches: list[str] = []
    for root, dirs, files in _walk(base):
        for name in files:
            if fnmatch.fnmatch(name, pattern):
                rel = (Path(root) / name).relative_to(base)
                matches.append(str(rel))
        if len(matches) >= 500:
            break
    return f"# glob {pattern} ({len(matches)} matches)\n" + "\n".join(matches[:500])


def _walk(base: Path):  # type: ignore[no-untyped-def]
    import os

    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        yield root, dirs, files


READ_FILE = AgentTool(
    name="read_file",
    description="Read a UTF-8 text file from the workspace. Optional offset/limit for line slicing.",
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path relative to workspace."},
            "offset": {"type": "integer", "default": 0},
            "limit": {"type": "integer", "default": 2000},
        },
        "required": ["path"],
    },
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_read_file,
)

WRITE_FILE = AgentTool(
    name="write_file",
    description="Create or overwrite a file in the workspace.",
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["path", "content"],
    },
    required_permission="workspace_write",
    is_concurrent_safe=False,
    mutates_workspace=True,
    execute=_write_file,
)

LIST_DIR = AgentTool(
    name="list_dir",
    description="List entries of a directory, hiding noisy build / vcs dirs.",
    input_schema={
        "type": "object",
        "properties": {"path": {"type": "string", "default": "."}},
    },
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_list_dir,
)

GLOB_FILES = AgentTool(
    name="glob_files",
    description="Find files matching a glob pattern (e.g. **/*.py).",
    input_schema={
        "type": "object",
        "properties": {
            "pattern": {"type": "string"},
            "path": {"type": "string", "default": "."},
        },
        "required": ["pattern"],
    },
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_glob_files,
)
