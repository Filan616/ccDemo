"""Sub-agent spawner: runs a child agent loop with restricted tools."""
from __future__ import annotations

from typing import Any

from agent.core.loop import run_agent_loop
from agent.core.state import AgentState
from agent.tools.executor import ToolExecutor
from agent.tools.registry import ToolRegistry
from agent.utils.logger import get_logger

log = get_logger(__name__)

MAX_CONCURRENT_SUBAGENTS = 3


async def spawn_subagent(
    task: str,
    allowed_tools: list[str],
    max_steps: int,
    parent_state: AgentState,
    full_registry: ToolRegistry,
    client: Any,
) -> str:
    """Run a sub-agent with restricted tools. Returns text summary."""
    restricted = full_registry.create_restricted(
        [t for t in allowed_tools if t != "agent_task"]
    )
    child_state = AgentState(
        working_dir=parent_state.working_dir,
        model=parent_state.model,
        max_tokens=parent_state.max_tokens,
        permission_mode=parent_state.permission_mode,
        sandbox_mode=parent_state.sandbox_mode,
        is_sub_agent=True,
        parent_state=parent_state,
        verify_on_edit=False,
    )
    executor = ToolExecutor(restricted)
    text_parts: list[str] = []
    async for ev in run_agent_loop(
        task, child_state, client, executor, max_turns=max_steps
    ):
        if ev.type == "text" and ev.text:
            text_parts.append(ev.text)
        elif ev.type == "done" and ev.text:
            text_parts.append(ev.text)
    return "".join(text_parts) or "(sub-agent produced no output)"
