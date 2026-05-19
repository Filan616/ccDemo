"""AST helpers shared by code_index modules."""
from __future__ import annotations

import ast
from pathlib import Path


def parse_file(path: str | Path) -> ast.Module | None:
    """Parse a Python file, returning None on syntax errors."""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    try:
        return ast.parse(text, filename=str(path))
    except SyntaxError:
        return None


def format_args(args: ast.arguments) -> str:
    parts: list[str] = []
    for a in args.posonlyargs:
        parts.append(a.arg)
    if args.posonlyargs:
        parts.append("/")
    for a in args.args:
        parts.append(a.arg)
    if args.vararg:
        parts.append(f"*{args.vararg.arg}")
    elif args.kwonlyargs:
        parts.append("*")
    for a in args.kwonlyargs:
        parts.append(a.arg)
    if args.kwarg:
        parts.append(f"**{args.kwarg.arg}")
    return ", ".join(parts)
