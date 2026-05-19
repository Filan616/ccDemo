"""Repo map: condensed view of project symbols. Capped at MAX_CHARS."""
from __future__ import annotations

import ast
import os
from pathlib import Path

from agent.code_index.ast_parser import format_args, parse_file
from agent.tools.fs import EXCLUDED_DIRS

MAX_CHARS = 60_000  # ~15K tokens at 4 chars/token


def build_repo_map(root: str | Path) -> str:
    root_path = Path(root).resolve()
    chunks: list[str] = [f"# Repo map: {root_path}\n"]
    file_count = 0
    for dirpath, dirs, files in os.walk(root_path):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        py_files = sorted(f for f in files if f.endswith(".py"))
        for fname in py_files:
            file_count += 1
            full = Path(dirpath) / fname
            rel = full.relative_to(root_path)
            tree = parse_file(full)
            if tree is None:
                chunks.append(f"\n## {rel}\n  (unparseable)\n")
                continue
            symbols: list[str] = []
            for node in tree.body:
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    arg_list = format_args(node.args)
                    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
                    symbols.append(f"  {prefix} {node.name}({arg_list})")
                elif isinstance(node, ast.ClassDef):
                    symbols.append(f"  class {node.name}")
                    for sub in node.body:
                        if isinstance(sub, ast.FunctionDef | ast.AsyncFunctionDef):
                            arg_list = format_args(sub.args)
                            prefix = "async def" if isinstance(sub, ast.AsyncFunctionDef) else "def"
                            symbols.append(f"    {prefix} {sub.name}({arg_list})")
                elif isinstance(node, ast.Assign):
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name) and tgt.id.isupper():
                            symbols.append(f"  {tgt.id} = ...")
            chunks.append(f"\n## {rel}\n" + ("\n".join(symbols) if symbols else "  (no symbols)"))
            joined = "".join(chunks)
            if len(joined) >= MAX_CHARS:
                chunks.append(
                    f"\n\n[...repo map truncated at {MAX_CHARS} chars, "
                    f"{file_count} files indexed...]"
                )
                return "".join(chunks)
    chunks.append(f"\n\n[repo map complete: {file_count} python files]")
    return "".join(chunks)
