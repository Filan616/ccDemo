"""Git worktree workspace isolation."""
from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

from agent.sandbox.workspace import Workspace


class GitWorktreeWorkspace(Workspace):
    def __init__(self, source_dir: str | Path, session_id: str) -> None:
        self._source = Path(source_dir).resolve()
        self._branch = f"agent/{session_id[:8]}"
        self._worktree_path: Path | None = None

    async def setup(self) -> str:
        wt_base = self._source / ".agent_worktree"
        wt_base.mkdir(parents=True, exist_ok=True)
        self._worktree_path = wt_base / self._branch.replace("/", "_")
        if self._worktree_path.exists():
            # reuse existing
            return str(self._worktree_path)
        proc = await asyncio.create_subprocess_exec(
            "git", "worktree", "add", "-b", self._branch, str(self._worktree_path), "HEAD",
            cwd=str(self._source),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(
                f"git worktree add failed: {stderr.decode('utf-8', errors='replace')}"
            )
        return str(self._worktree_path)

    async def teardown(self, remove_branch: bool = False) -> None:
        if self._worktree_path is None:
            return
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(self._worktree_path)],
            cwd=str(self._source),
            capture_output=True,
        )
        if remove_branch:
            subprocess.run(
                ["git", "branch", "-D", self._branch],
                cwd=str(self._source),
                capture_output=True,
            )

    def working_dir(self) -> str:
        return str(self._worktree_path) if self._worktree_path else str(self._source)

    @property
    def branch_name(self) -> str:
        return self._branch
