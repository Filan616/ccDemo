"""TodoRead / TodoWrite tools. Enforces single in_progress invariant."""
from __future__ import annotations

import uuid
from typing import Any

from agent.core.state import AgentState, TodoItem, TodoStatus
from agent.tools.base import AgentTool


async def _todo_read(input: dict[str, Any], state: AgentState) -> str:
    if not state.todo_list:
        return "(no todos)"
    lines = ["# TodoList"]
    for t in state.todo_list:
        lines.append(f"- [{t.status.value}] ({t.priority}) {t.content}  id={t.id}")
        if t.note:
            lines.append(f"    note: {t.note}")
    return "\n".join(lines)


async def _todo_write(input: dict[str, Any], state: AgentState) -> str:
    """Replace the entire TodoList.

    Schema:
      items: list of {id?, content, status, priority?}
    """
    raw = input.get("items", [])
    if not isinstance(raw, list):
        return "ERROR: items must be a list"
    new_list: list[TodoItem] = []
    in_progress_count = 0
    for entry in raw:
        if not isinstance(entry, dict):
            return "ERROR: each todo entry must be an object"
        content = str(entry.get("content", "")).strip()
        if not content:
            return "ERROR: todo content cannot be empty"
        status_raw = str(entry.get("status", "pending"))
        try:
            status = TodoStatus(status_raw)
        except ValueError:
            return f"ERROR: invalid status: {status_raw}"
        if status == TodoStatus.IN_PROGRESS:
            in_progress_count += 1
        priority = entry.get("priority", "medium")
        if priority not in ("high", "medium", "low"):
            priority = "medium"
        new_list.append(
            TodoItem(
                id=str(entry.get("id") or uuid.uuid4()),
                content=content,
                status=status,
                priority=priority,  # type: ignore[arg-type]
                note=entry.get("note"),
            )
        )
    if in_progress_count > 1:
        return f"ERROR: at most one todo may be in_progress (got {in_progress_count})"
    state.todo_list = new_list
    return f"updated TodoList ({len(new_list)} items)"


TODO_READ = AgentTool(
    name="TodoRead",
    description="Read the current TodoList.",
    input_schema={"type": "object", "properties": {}},
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_todo_read,
)

TODO_WRITE = AgentTool(
    name="TodoWrite",
    description="Replace the TodoList. At most one item may be in_progress.",
    input_schema={
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "content": {"type": "string"},
                        "status": {"type": "string"},
                        "priority": {"type": "string"},
                        "note": {"type": "string"},
                    },
                    "required": ["content"],
                },
            }
        },
        "required": ["items"],
    },
    required_permission="readonly",
    is_concurrent_safe=False,
    mutates_workspace=False,
    execute=_todo_write,
)
