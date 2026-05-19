"""Symbol index: find_definition + find_usages."""
from __future__ import annotations

import ast
import os
from dataclasses import dataclass
from pathlib import Path

from agent.code_index.ast_parser import parse_file
from agent.tools.fs import EXCLUDED_DIRS


@dataclass(frozen=True)
class Location:
    file: str
    line: int
    kind: str  # "def" | "usage" | "class"
    snippet: str


def _collect_call_name(node: ast.Call) -> str | None:
    fn = node.func
    if isinstance(fn, ast.Name):
        return fn.id
    if isinstance(fn, ast.Attribute):
        return fn.attr
    return None


def find_definition(root: str | Path, name: str) -> list[Location]:
    out: list[Location] = []
    root_path = Path(root).resolve()
    for dirpath, dirs, files in os.walk(root_path):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        for fname in files:
            if not fname.endswith(".py"):
                continue
            p = Path(dirpath) / fname
            tree = parse_file(p)
            if tree is None:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name:
                    out.append(
                        Location(
                            file=str(p.relative_to(root_path)),
                            line=node.lineno,
                            kind="def",
                            snippet=f"def {node.name}(...)",
                        )
                    )
                elif isinstance(node, ast.ClassDef) and node.name == name:
                    out.append(
                        Location(
                            file=str(p.relative_to(root_path)),
                            line=node.lineno,
                            kind="class",
                            snippet=f"class {node.name}",
                        )
                    )
    return out


def find_usages(root: str | Path, name: str) -> list[Location]:
    out: list[Location] = []
    root_path = Path(root).resolve()
    for dirpath, dirs, files in os.walk(root_path):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        for fname in files:
            if not fname.endswith(".py"):
                continue
            p = Path(dirpath) / fname
            tree = parse_file(p)
            if tree is None:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and _collect_call_name(node) == name:
                    out.append(
                        Location(
                            file=str(p.relative_to(root_path)),
                            line=node.lineno,
                            kind="usage",
                            snippet=f"{name}(...)",
                        )
                    )
    return out


def format_locations(locs: list[Location]) -> str:
    if not locs:
        return "(no matches)"
    return "\n".join(f"{loc.file}:{loc.line}\t[{loc.kind}] {loc.snippet}" for loc in locs)
