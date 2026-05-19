"""Phase 10 interrupt / checkpoint tests."""
from __future__ import annotations

from pathlib import Path

import pytest

from agent.core.state import AgentState, TodoItem, TodoStatus
from agent.runtime.checkpoint import load_checkpoint, save_checkpoint
from agent.runtime.command_queue import CommandQueue, UserCommand
from agent.runtime.interrupt import request_interrupt


@pytest.mark.asyncio
async def test_interrupt_sets_abort() -> None:
    state = AgentState()
    assert not state.abort_event.is_set()
    await request_interrupt(state)
    assert state.abort_event.is_set()


@pytest.mark.asyncio
async def test_command_queue_drain() -> None:
    q = CommandQueue()
    q.put_nowait(UserCommand(text="hello"))
    q.put_nowait(UserCommand(text="/interrupt", is_interrupt=True))
    items = q.drain()
    assert len(items) == 2
    assert items[1].is_interrupt


def test_checkpoint_roundtrip(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path))
    state.messages = [{"role": "user", "content": "task"}]
    state.todo_list.append(TodoItem(id="t1", content="do x", status=TodoStatus.IN_PROGRESS))
    state.turn_count = 5
    state.verification.attempts = 2
    p = save_checkpoint(state)
    assert p.exists()
    loaded = load_checkpoint(p)
    assert loaded.session_id == state.session_id
    assert loaded.messages == state.messages
    assert len(loaded.todo_list) == 1
    assert loaded.todo_list[0].content == "do x"
    assert loaded.turn_count == 5
    assert loaded.verification.attempts == 2


@pytest.mark.asyncio
async def test_resume_preserves_messages(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path))
    state.messages = [
        {"role": "user", "content": "start"},
        {"role": "assistant", "content": "ok"},
    ]
    p = save_checkpoint(state)
    restored = load_checkpoint(p)
    assert len(restored.messages) == 2
    assert restored.messages[0]["content"] == "start"
