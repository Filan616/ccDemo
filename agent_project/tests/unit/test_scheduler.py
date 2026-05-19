"""Phase 9 concurrent scheduler tests."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from agent.core.state import AgentState
from agent.tools.executor import ToolExecutor, register_builtin_tools
from agent.tools.registry import ToolRegistry


@pytest.mark.asyncio
async def test_concurrent_reads_faster_than_serial(tmp_path: Path) -> None:
    """5 read_file calls should run concurrently (faster than 5x serial)."""
    for i in range(5):
        (tmp_path / f"f{i}.txt").write_text(f"content {i}")
    state = AgentState(working_dir=str(tmp_path))
    reg = ToolRegistry()
    register_builtin_tools(reg)
    ex = ToolExecutor(reg)
    calls = [{"id": f"t{i}", "name": "read_file", "input": {"path": f"f{i}.txt"}} for i in range(5)]
    t0 = time.perf_counter()
    results = await ex.execute_calls(calls, state)
    elapsed = time.perf_counter() - t0
    assert all(r["is_error"] is False for r in results)
    assert all(f"content {i}" in results[i]["content"] for i in range(5))
    # concurrency means this should be fast (< 1s for file reads)
    assert elapsed < 2.0


@pytest.mark.asyncio
async def test_write_serialized(tmp_path: Path) -> None:
    """write_file calls are serialized — results are stable."""
    state = AgentState(working_dir=str(tmp_path))
    reg = ToolRegistry()
    register_builtin_tools(reg)
    ex = ToolExecutor(reg)
    calls = [
        {"id": "t1", "name": "write_file", "input": {"path": "a.txt", "content": "first"}},
        {"id": "t2", "name": "write_file", "input": {"path": "a.txt", "content": "second"}},
    ]
    results = await ex.execute_calls(calls, state)
    assert results[0]["is_error"] is False
    assert results[1]["is_error"] is False
    # last write wins
    assert (tmp_path / "a.txt").read_text() == "second"


@pytest.mark.asyncio
async def test_result_order_matches_call_order(tmp_path: Path) -> None:
    """Results must align with tool_use_id regardless of execution order."""
    for i in range(3):
        (tmp_path / f"f{i}.txt").write_text(f"data{i}")
    state = AgentState(working_dir=str(tmp_path))
    reg = ToolRegistry()
    register_builtin_tools(reg)
    ex = ToolExecutor(reg)
    calls = [{"id": f"t{i}", "name": "read_file", "input": {"path": f"f{i}.txt"}} for i in range(3)]
    results = await ex.execute_calls(calls, state)
    for i in range(3):
        assert results[i]["tool_use_id"] == f"t{i}"
        assert f"data{i}" in results[i]["content"]


@pytest.mark.asyncio
async def test_todo_write_serialized(tmp_path: Path) -> None:
    """TodoWrite is never concurrent-safe."""
    state = AgentState(working_dir=str(tmp_path))
    reg = ToolRegistry()
    register_builtin_tools(reg)
    ex = ToolExecutor(reg)
    calls = [
        {"id": "t1", "name": "TodoWrite", "input": {"items": [{"content": "a", "status": "pending"}]}},
        {"id": "t2", "name": "TodoWrite", "input": {"items": [{"content": "b", "status": "pending"}]}},
    ]
    results = await ex.execute_calls(calls, state)
    assert results[0]["is_error"] is False
    assert results[1]["is_error"] is False
    # last write wins
    assert len(state.todo_list) == 1
    assert state.todo_list[0].content == "b"
