"""AgentTool dataclass + executor protocol contract."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

ToolExecutorFn = Callable[[dict[str, Any], Any], Awaitable[str]]


@dataclass(frozen=True)
class AgentTool:
    name: str
    description: str
    input_schema: dict[str, Any]
    required_permission: str
    is_concurrent_safe: bool
    mutates_workspace: bool
    execute: ToolExecutorFn

    def to_anthropic_schema(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }
