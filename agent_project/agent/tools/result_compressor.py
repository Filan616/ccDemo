"""Compresses tool outputs before injection into messages."""
from __future__ import annotations

import re

TOOL_LIMITS: dict[str, int] = {
    "bash": 8000,
    "read_file": 12000,
    "search_files": 6000,
    "web_fetch": 10000,
    "list_dir": 4000,
    "repo_map": 12000,
    "__default__": 5000,
}


_PYTEST_HEAD_RE = re.compile(r"^(FAILED|ERROR|_+ |={5,})", re.M)
_TRACEBACK_RE = re.compile(r"Traceback \(most recent call last\):", re.M)


def _looks_like_pytest(text: str) -> bool:
    return (
        "PASSED" in text
        or "FAILED" in text
        or "ERROR" in text
        or "= test session starts =" in text
        or "==== " in text
    )


def _compress_test_output(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    lines = text.splitlines()
    keep: list[str] = []
    keep_idx: set[int] = set()
    for i, line in enumerate(lines):
        if _PYTEST_HEAD_RE.search(line) or "Traceback" in line or "Error" in line:
            for j in range(max(0, i - 2), min(len(lines), i + 6)):
                if j not in keep_idx:
                    keep_idx.add(j)
                    keep.append(lines[j])
    tail = "\n".join(lines[-30:])
    joined = "\n".join(keep)
    body = (
        f"[Compressed pytest output | original={len(text)} chars]\n"
        f"--- FAILURES / ERRORS ---\n{joined}\n"
        f"--- TAIL ---\n{tail}"
    )
    if len(body) > limit:
        body = body[: limit - 100] + "\n[...truncated...]"
    return body


def _head_tail(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    half = (limit - 80) // 2
    head = text[:half]
    tail = text[-half:]
    omitted = len(text) - half * 2
    return (
        f"[Compressed | original={len(text)} chars, omitted={omitted} chars in middle]\n"
        f"{head}\n...[truncated {omitted} chars]...\n{tail}"
    )


def compress_tool_result(tool_name: str, raw: str) -> str:
    limit = TOOL_LIMITS.get(tool_name, TOOL_LIMITS["__default__"])
    if not raw:
        return ""
    if (tool_name in ("bash", "run_tests")) and _looks_like_pytest(raw):
        return _compress_test_output(raw, limit)
    if len(raw) <= limit:
        return raw
    return _head_tail(raw, limit)
