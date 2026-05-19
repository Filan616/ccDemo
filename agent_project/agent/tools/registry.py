"""ToolRegistry: name -> AgentTool. Supports restricted views for sub-agents."""
from __future__ import annotations

from typing import Any

from agent.tools.base import AgentTool


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, AgentTool] = {}

    def register(self, tool: AgentTool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> AgentTool | None:
        return self._tools.get(name)

    def all(self) -> list[AgentTool]:
        return list(self._tools.values())

    def schemas(self) -> list[dict[str, Any]]:
        return [t.to_anthropic_schema() for t in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def create_restricted(self, allowed: list[str]) -> "ToolRegistry":
        r = ToolRegistry()
        for name in allowed:
            if name in self._tools:
                r.register(self._tools[name])
        return r
