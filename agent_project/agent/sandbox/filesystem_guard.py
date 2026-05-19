"""Filesystem guard: extra layer ensuring all writes stay in workspace."""
from __future__ import annotations

from pathlib import Path

from agent.utils.paths import ensure_inside


class FilesystemGuard:
    def __init__(self, workspace_root: str | Path) -> None:
        self.root = Path(workspace_root).resolve()

    def validate_write(self, path: str | Path) -> Path:
        return ensure_inside(path, self.root)

    def validate_read(self, path: str | Path) -> Path:
        return ensure_inside(path, self.root)
