"""Phase 8 workspace isolation tests."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from agent.sandbox.docker_executor import DockerConfig
from agent.sandbox.filesystem_guard import FilesystemGuard
from agent.sandbox.git_worktree import GitWorktreeWorkspace
from agent.sandbox.workspace import HostWorkspace
from agent.utils.paths import PathSecurityError


@pytest.mark.asyncio
async def test_host_workspace(tmp_path: Path) -> None:
    ws = HostWorkspace(tmp_path)
    d = await ws.setup()
    assert d == str(tmp_path.resolve())
    await ws.teardown()


@pytest.mark.asyncio
async def test_worktree_creates_branch(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    (tmp_path / "x.txt").write_text("hi")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=tmp_path, check=True)

    ws = GitWorktreeWorkspace(tmp_path, "test1234")
    wt_dir = await ws.setup()
    assert Path(wt_dir).exists()
    assert (Path(wt_dir) / "x.txt").read_text() == "hi"
    # modify in worktree
    (Path(wt_dir) / "x.txt").write_text("changed")
    # main branch unchanged
    assert (tmp_path / "x.txt").read_text() == "hi"
    # default teardown keeps branch
    await ws.teardown(remove_branch=False)
    # branch should still exist
    r = subprocess.run(
        ["git", "branch", "--list", ws.branch_name],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert ws.branch_name.split("/")[-1] in r.stdout


def test_filesystem_guard_blocks_escape(tmp_path: Path) -> None:
    guard = FilesystemGuard(tmp_path)
    with pytest.raises(PathSecurityError):
        guard.validate_write(tmp_path / ".." / "escape.txt")


def test_filesystem_guard_allows_inside(tmp_path: Path) -> None:
    guard = FilesystemGuard(tmp_path)
    p = guard.validate_write(tmp_path / "sub" / "file.txt")
    assert str(p).startswith(str(tmp_path.resolve()))


def test_docker_config_defaults() -> None:
    c = DockerConfig()
    assert c.network == "none"
    assert c.memory == "512m"
