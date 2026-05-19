"""MCP client stub: loads config, exposes ExternalToolProvider interface."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent.tools.base import AgentTool


@dataclass
class MCPServerConfig:
    name: str
    command: str
    args: list[str]


def load_mcp_config(working_dir: str | Path) -> list[MCPServerConfig]:
    p = Path(working_dir) / ".claude" / "mcp.json"
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    servers = data.get("servers", [])
    return [MCPServerConfig(name=s["name"], command=s["command"], args=s.get("args", [])) for s in servers]


class ExternalToolProvider:
    """Stub for MCP tool provider. Phase 12 only loads config; actual protocol is deferred."""

    def __init__(self, config: list[MCPServerConfig]) -> None:
        self._config = config

    async def list_tools(self) -> list[AgentTool]:
        return []

    async def call_tool(self, name: str, input: dict[str, Any]) -> str:
        return f"MCP tool {name} not yet implemented"
