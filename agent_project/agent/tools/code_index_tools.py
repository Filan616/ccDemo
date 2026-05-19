"""Expose code-index as tools."""
from __future__ import annotations

from typing import Any

from agent.code_index.dependency_graph import build_graph, impact_set
from agent.code_index.repo_map import build_repo_map
from agent.code_index.symbol_index import find_definition, find_usages, format_locations
from agent.core.state import AgentState
from agent.tools.base import AgentTool


async def _repo_map(input: dict[str, Any], state: AgentState) -> str:
    return build_repo_map(state.working_dir)


async def _find_symbol(input: dict[str, Any], state: AgentState) -> str:
    name = input["name"]
    return format_locations(find_definition(state.working_dir, name))


async def _find_usages(input: dict[str, Any], state: AgentState) -> str:
    name = input["name"]
    return format_locations(find_usages(state.working_dir, name))


async def _dependency_trace(input: dict[str, Any], state: AgentState) -> str:
    module = input["module"]
    depth = int(input.get("depth", 2))
    g = build_graph(state.working_dir)
    impact = impact_set(g, module, depth=depth)
    return f"# Modules transitively depending on {module} (depth={depth})\n" + "\n".join(
        sorted(impact)
    )


REPO_MAP = AgentTool(
    name="repo_map",
    description="Return a compressed map of all top-level symbols in the workspace.",
    input_schema={"type": "object", "properties": {}},
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_repo_map,
)

FIND_SYMBOL = AgentTool(
    name="find_symbol",
    description="Locate function/class definitions by name.",
    input_schema={
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    },
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_find_symbol,
)

FIND_USAGES = AgentTool(
    name="find_usages",
    description="Locate call sites of a symbol.",
    input_schema={
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    },
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_find_usages,
)

DEPENDENCY_TRACE = AgentTool(
    name="dependency_trace",
    description="Find modules transitively depending on the given module.",
    input_schema={
        "type": "object",
        "properties": {
            "module": {"type": "string"},
            "depth": {"type": "integer", "default": 2},
        },
        "required": ["module"],
    },
    required_permission="readonly",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_dependency_trace,
)
