"""Permission engine. Wraps static rules + grants + optional UI prompt."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from agent.core.errors import PermissionDeniedError
from agent.core.state import AgentState
from agent.permissions.grants import GrantScope, PermissionGrant, make_fingerprint
from agent.permissions.rules import static_decision
from agent.tools.base import AgentTool
from agent.tools.bash import is_command_blocked
from agent.utils.paths import SENSITIVE_NAMES, SENSITIVE_SUFFIXES

# A reviewer is an async callable that asks the user and returns:
#   "once"     -> allow this single call
#   "session"  -> allow same fingerprint for the rest of the session
#   "deny"     -> refuse
Reviewer = Callable[[AgentTool, dict[str, Any], AgentState], Awaitable[str]]


async def _auto_deny_reviewer(
    tool: AgentTool, input: dict[str, Any], state: AgentState
) -> str:
    return "deny"


class PermissionEngine:
    def __init__(self, reviewer: Reviewer | None = None) -> None:
        self.reviewer = reviewer or _auto_deny_reviewer

    async def check(self, tool: AgentTool, input: dict[str, Any], state: AgentState) -> None:
        # 1) absolute blocks (bash safety)
        if tool.name == "bash":
            reason = is_command_blocked(input.get("command", ""))
            if reason:
                raise PermissionDeniedError(reason)

        # 2) sensitive files always blocked unless an explicit session grant exists
        path = input.get("path")
        if path:
            from pathlib import Path
            p = Path(path)
            if p.name in SENSITIVE_NAMES or p.suffix in SENSITIVE_SUFFIXES:
                # check grants
                fp = make_fingerprint(tool.name, input)
                if not any(
                    g.tool_name == tool.name and g.fingerprint == fp
                    and g.scope == GrantScope.SESSION
                    for g in state.granted_permissions
                ):
                    raise PermissionDeniedError(f"sensitive file blocked: {p}")

        # 3) per-mode static decision
        decision = static_decision(state.permission_mode, tool.required_permission)

        # 4) session grants override prompt/deny
        fp = make_fingerprint(tool.name, input)
        granted = any(
            g.tool_name == tool.name
            and g.fingerprint == fp
            and g.scope == GrantScope.SESSION
            for g in state.granted_permissions
        )
        if granted:
            return

        if decision == "allow":
            return
        if decision == "deny":
            raise PermissionDeniedError(
                f"{tool.name} ({tool.required_permission}) denied by mode={state.permission_mode.value}"
            )

        # decision == "prompt"
        verdict = await self.reviewer(tool, input, state)
        if verdict == "deny":
            raise PermissionDeniedError(f"user denied {tool.name}")
        if verdict == "session":
            state.granted_permissions.append(
                PermissionGrant(tool_name=tool.name, fingerprint=fp, scope=GrantScope.SESSION)
            )
        # ONCE just passes through
