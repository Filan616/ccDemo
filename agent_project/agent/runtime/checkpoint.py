"""Checkpoint: save/restore session state for resume after interrupt."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agent.core.session import session_dir
from agent.core.state import AgentState, TodoItem, TodoStatus, VerificationState


def _state_to_dict(state: AgentState) -> dict[str, Any]:
    return {
        "session_id": state.session_id,
        "messages": state.messages,
        "working_dir": state.working_dir,
        "model": state.model,
        "permission_mode": state.permission_mode.value,
        "sandbox_mode": state.sandbox_mode.value,
        "todo_list": [
            {"id": t.id, "content": t.content, "status": t.status.value, "priority": t.priority}
            for t in state.todo_list
        ],
        "verify_on_edit": state.verify_on_edit,
        "verification": {
            "attempts": state.verification.attempts,
            "max_attempts": state.verification.max_attempts,
            "last_failure_signature": state.verification.last_failure_signature,
            "repeat_count": state.verification.repeat_count,
        },
        "token_count": state.token_count,
        "turn_count": state.turn_count,
    }


def save_checkpoint(state: AgentState) -> Path:
    d = session_dir(state.working_dir)
    path = d / f"{state.session_id}_checkpoint.json"
    data = _state_to_dict(state)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_checkpoint(path: str | Path) -> AgentState:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    from agent.api.types import PermissionMode, SandboxMode

    state = AgentState(
        session_id=data["session_id"],
        messages=data["messages"],
        working_dir=data["working_dir"],
        model=data["model"],
        permission_mode=PermissionMode(data["permission_mode"]),
        sandbox_mode=SandboxMode(data["sandbox_mode"]),
        verify_on_edit=data.get("verify_on_edit", True),
        token_count=data.get("token_count", 0),
        turn_count=data.get("turn_count", 0),
    )
    for t in data.get("todo_list", []):
        state.todo_list.append(
            TodoItem(id=t["id"], content=t["content"], status=TodoStatus(t["status"]),
                     priority=t.get("priority", "medium"))
        )
    v = data.get("verification", {})
    state.verification = VerificationState(
        attempts=v.get("attempts", 0),
        max_attempts=v.get("max_attempts", 3),
        last_failure_signature=v.get("last_failure_signature"),
        repeat_count=v.get("repeat_count", 0),
    )
    return state
