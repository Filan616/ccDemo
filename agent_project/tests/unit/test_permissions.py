"""Phase 5 permission tests."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agent.api.types import PermissionMode
from agent.core.errors import PermissionDeniedError
from agent.core.state import AgentState
from agent.permissions.engine import PermissionEngine
from agent.permissions.grants import GrantScope, PermissionGrant, make_fingerprint
from agent.tools.bash import BASH
from agent.tools.fs import READ_FILE, WRITE_FILE


@pytest.mark.asyncio
async def test_readonly_blocks_write(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path), permission_mode=PermissionMode.READONLY)
    engine = PermissionEngine()
    with pytest.raises(PermissionDeniedError):
        await engine.check(WRITE_FILE, {"path": "a.txt", "content": "x"}, state)


@pytest.mark.asyncio
async def test_readonly_allows_read(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path), permission_mode=PermissionMode.READONLY)
    engine = PermissionEngine()
    await engine.check(READ_FILE, {"path": "a.txt"}, state)  # no exception


@pytest.mark.asyncio
async def test_prompt_mode_invokes_reviewer(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path), permission_mode=PermissionMode.PROMPT)
    asked: list[str] = []

    async def reviewer(tool, input, state) -> str:  # type: ignore[no-untyped-def]
        asked.append(tool.name)
        return "once"

    engine = PermissionEngine(reviewer=reviewer)
    await engine.check(WRITE_FILE, {"path": "a.txt", "content": "x"}, state)
    assert asked == ["write_file"]


@pytest.mark.asyncio
async def test_prompt_session_grant_does_not_generalize(tmp_path: Path) -> None:
    """Allowing `bash pytest` must NOT also allow `bash rm -rf .`"""
    state = AgentState(working_dir=str(tmp_path), permission_mode=PermissionMode.PROMPT)
    asked: list[dict[str, Any]] = []

    async def reviewer(tool, input, state) -> str:  # type: ignore[no-untyped-def]
        asked.append(dict(input))
        return "session"

    engine = PermissionEngine(reviewer=reviewer)
    await engine.check(BASH, {"command": "pytest"}, state)
    # Same command auto-allows
    await engine.check(BASH, {"command": "pytest"}, state)
    assert len(asked) == 1
    # Different command must trigger another prompt
    await engine.check(BASH, {"command": "ls"}, state)
    assert len(asked) == 2


@pytest.mark.asyncio
async def test_allow_mode_still_blocks_absolute(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path), permission_mode=PermissionMode.ALLOW)
    engine = PermissionEngine()
    with pytest.raises(PermissionDeniedError):
        await engine.check(BASH, {"command": "rm -rf /"}, state)


@pytest.mark.asyncio
async def test_sensitive_file_blocked_in_allow_mode(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path), permission_mode=PermissionMode.ALLOW)
    engine = PermissionEngine()
    with pytest.raises(PermissionDeniedError):
        await engine.check(READ_FILE, {"path": ".env"}, state)


def test_fingerprint_stable() -> None:
    a = make_fingerprint("bash", {"command": "ls"})
    b = make_fingerprint("bash", {"command": "ls"})
    c = make_fingerprint("bash", {"command": "ls -la"})
    assert a == b
    assert a != c


def test_grant_dataclass() -> None:
    g = PermissionGrant(tool_name="bash", fingerprint="abc", scope=GrantScope.SESSION)
    assert g.tool_name == "bash"
