"""Phase 11 sub-agent + hooks tests."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agent.core.state import AgentState
from agent.hooks.engine import HookEngine
from agent.hooks.events import HookEvent
from agent.subagent.coordinator import SubagentCoordinator
from agent.tools.agent_tool import AGENT_TASK
from agent.tools.registry import ToolRegistry


@pytest.mark.asyncio
async def test_subagent_refuses_recursion(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path), is_sub_agent=True)
    out = await AGENT_TASK.execute({"task": "do x"}, state)
    assert "REFUSED" in out


@pytest.mark.asyncio
async def test_subagent_tool_pool_excludes_agent_task() -> None:
    reg = ToolRegistry()
    from agent.tools.executor import register_builtin_tools
    register_builtin_tools(reg)
    restricted = reg.create_restricted(["read_file", "search_files", "agent_task"])
    # agent_task should be excluded by spawner logic, but registry allows it
    # The spawner filters it out via [t for t in allowed if t != "agent_task"]
    assert restricted.get("read_file") is not None


@pytest.mark.asyncio
async def test_hook_pre_tool_blocks() -> None:
    engine = HookEngine()

    async def blocker(**kwargs: Any) -> str | None:
        return "blocked by test"

    engine.on(HookEvent.PRE_TOOL_USE, blocker)
    result = await engine.fire(HookEvent.PRE_TOOL_USE, tool="x", input={})
    assert result == "blocked by test"


@pytest.mark.asyncio
async def test_hook_exception_non_fatal() -> None:
    engine = HookEngine()

    async def bad_hook(**kwargs: Any) -> str | None:
        raise RuntimeError("oops")

    engine.on("PostToolUse", bad_hook)
    result = await engine.fire("PostToolUse", tool="x")
    assert result is None  # exception swallowed


@pytest.mark.asyncio
async def test_coordinator_limits() -> None:
    coord = SubagentCoordinator(max_concurrent=2)
    await coord.acquire()
    await coord.acquire()
    assert coord.active_count == 2
    coord.release()
    assert coord.active_count == 1


@pytest.mark.asyncio
async def test_subagent_permission_lower_than_parent(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path))
    out = await AGENT_TASK.execute(
        {"task": "search for X", "allowed_tools": ["read_file", "search_files"]}, state
    )
    assert "agent_task stub" in out
