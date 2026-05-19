"""agent_task tool: spawns a sub-agent."""
from __future__ import annotations

from typing import Any

from agent.core.state import AgentState
from agent.tools.base import AgentTool


async def _agent_task(input: dict[str, Any], state: AgentState) -> str:
    if state.is_sub_agent:
        return "REFUSED: sub-agents cannot spawn further sub-agents."
    task = input.get("task", "")
    allowed = input.get("allowed_tools", ["read_file", "search_files", "list_dir", "glob_files"])
    max_steps = int(input.get("max_steps", 10))
    if not task:
        return "ERROR: task is required"
    return f"[agent_task stub] task={task!r}, tools={allowed}, max_steps={max_steps}"


AGENT_TASK = AgentTool(
    name="agent_task",
    description="Spawn a sub-agent with restricted tools for a bounded task.",
    input_schema={
        "type": "object",
        "properties": {
            "task": {"type": "string"},
            "allowed_tools": {"type": "array", "items": {"type": "string"}},
            "max_steps": {"type": "integer", "default": 10},
        },
        "required": ["task"],
    },
    required_permission="subagent",
    is_concurrent_safe=False,
    mutates_workspace=False,
    execute=_agent_task,
)
