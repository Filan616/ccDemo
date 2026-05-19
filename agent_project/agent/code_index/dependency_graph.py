"""Simple import-based dependency graph."""
from __future__ import annotations

import ast
import os
from pathlib import Path

from agent.code_index.ast_parser import parse_file
from agent.tools.fs import EXCLUDED_DIRS


def _module_name(root: Path, file: Path) -> str:
    rel = file.relative_to(root).with_suffix("")
    parts = rel.parts
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def build_graph(root: str | Path) -> dict[str, set[str]]:
    root_path = Path(root).resolve()
    graph: dict[str, set[str]] = {}
    for dirpath, dirs, files in os.walk(root_path):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        for fname in files:
            if not fname.endswith(".py"):
                continue
            p = Path(dirpath) / fname
            tree = parse_file(p)
            if tree is None:
                continue
            mod = _module_name(root_path, p)
            deps: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        deps.add(alias.name)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    deps.add(node.module)
            graph[mod] = deps
    return graph


def find_dependencies(graph: dict[str, set[str]], module: str) -> set[str]:
    return graph.get(module, set())


def find_dependents(graph: dict[str, set[str]], module: str) -> set[str]:
    out: set[str] = set()
    for mod, deps in graph.items():
        if any(d == module or d.startswith(module + ".") for d in deps):
            out.add(mod)
    return out


def impact_set(graph: dict[str, set[str]], module: str, depth: int = 2) -> set[str]:
    frontier = {module}
    seen: set[str] = set()
    for _ in range(depth):
        new: set[str] = set()
        for m in frontier:
            new |= find_dependents(graph, m)
        new -= seen
        seen |= new
        frontier = new
    return seen
