"""Phase 6 memory / Todo / compaction tests."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agent.core.state import AgentState, TodoStatus
from agent.memory.compaction import compact_messages, messages_token_estimate
from agent.memory.tool_result_store import ToolResultStore
from agent.tools.todo import TODO_READ, TODO_WRITE


@pytest.mark.asyncio
async def test_todo_write_then_read(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path))
    await TODO_WRITE.execute(
        {
            "items": [
                {"content": "first", "status": "pending"},
                {"content": "second", "status": "in_progress"},
            ]
        },
        state,
    )
    out = await TODO_READ.execute({}, state)
    assert "first" in out
    assert "second" in out


@pytest.mark.asyncio
async def test_todo_two_in_progress_rejected(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path))
    out = await TODO_WRITE.execute(
        {
            "items": [
                {"content": "a", "status": "in_progress"},
                {"content": "b", "status": "in_progress"},
            ]
        },
        state,
    )
    assert "ERROR" in out
    assert not state.todo_list  # state not mutated


def test_compact_preserves_original_task() -> None:
    state = AgentState()
    state.messages = [{"role": "user", "content": "Original task: build X"}]
    for i in range(50):
        state.messages.append({"role": "assistant", "content": f"thinking step {i} " * 50})
    state.turn_count = 50
    before = messages_token_estimate(state.messages)
    compact_messages(state)
    after = messages_token_estimate(state.messages)
    assert after < before * 0.6
    assert any("Original task" in str(m.get("content", "")) for m in state.messages)


def test_tool_result_store_roundtrip(tmp_path: Path) -> None:
    store = ToolResultStore(tmp_path, "sess1")
    big = "x" * 100_000
    store.save("tu1", "read_file", big)
    assert store.load("tu1") == big


def test_compact_keeps_recent_messages() -> None:
    state = AgentState()
    state.messages = [{"role": "user", "content": "task"}]
    for i in range(50):
        state.messages.append({"role": "assistant", "content": f"step {i}"})
    state.turn_count = 50
    compact_messages(state)
    # last assistant message must still be visible
    contents: list[Any] = [m.get("content") for m in state.messages]
    flat = "\n".join(str(c) for c in contents)
    assert "step 49" in flat


def test_todo_status_constraints() -> None:
    assert TodoStatus.IN_PROGRESS.value == "in_progress"
    assert TodoStatus.PENDING.value == "pending"
