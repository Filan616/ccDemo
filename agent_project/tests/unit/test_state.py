"""Phase 1 AgentState tests."""
from __future__ import annotations

from agent.api.types import PermissionMode, SandboxMode
from agent.core.state import AgentState, TodoItem, TodoStatus


def test_state_defaults() -> None:
    s = AgentState()
    assert s.session_id
    assert s.messages == []
    assert s.permission_mode in PermissionMode
    assert s.sandbox_mode in SandboxMode
    assert s.verification.attempts == 0


def test_state_reads_env(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("AGENT_PERMISSION_MODE", "readonly")
    monkeypatch.setenv("AGENT_SANDBOX", "worktree")
    s = AgentState()
    assert s.permission_mode == PermissionMode.READONLY
    assert s.sandbox_mode == SandboxMode.WORKTREE


def test_todo_item_default_pending() -> None:
    t = TodoItem(id="1", content="do x")
    assert t.status == TodoStatus.PENDING
