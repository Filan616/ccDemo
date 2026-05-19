"""Loads CLAUDE.md from ~/.claude and project hierarchy."""
from __future__ import annotations

from pathlib import Path


def load_memory(working_dir: str | Path) -> str:
    """Concatenate memory sources in order. Always returns a string (may be empty)."""
    chunks: list[str] = []

    home = Path.home() / ".claude" / "MEMORY.md"
    if home.is_file():
        chunks.append(f"# Global memory: {home}\n{home.read_text(encoding='utf-8', errors='replace')}")

    cur = Path(working_dir).resolve()
    for parent in [cur, *cur.parents]:
        candidate = parent / ".claude" / "CLAUDE.md"
        if candidate.is_file():
            chunks.append(
                f"# Project memory: {candidate}\n"
                f"{candidate.read_text(encoding='utf-8', errors='replace')}"
            )

    for fallback in ("MINICODE.md", "AGENT.md"):
        cand = cur / fallback
        if cand.is_file():
            chunks.append(f"# Local memory: {cand}\n{cand.read_text(encoding='utf-8', errors='replace')}")

    return "\n\n".join(chunks)
