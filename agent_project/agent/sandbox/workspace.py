"""Workspace abstraction: host / worktree / docker."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class Workspace(ABC):
    @abstractmethod
    async def setup(self) -> str:
        """Prepare workspace. Returns the working directory path."""

    @abstractmethod
    async def teardown(self, remove_branch: bool = False) -> None:
        """Cleanup. Default keeps branch."""

    @abstractmethod
    def working_dir(self) -> str: ...


class HostWorkspace(Workspace):
    def __init__(self, path: str | Path) -> None:
        self._path = str(Path(path).resolve())

    async def setup(self) -> str:
        return self._path

    async def teardown(self, remove_branch: bool = False) -> None:
        pass

    def working_dir(self) -> str:
        return self._path
