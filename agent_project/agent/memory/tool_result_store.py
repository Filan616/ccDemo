"""Tool result store: keeps full output on disk, exposes preview by id."""
from __future__ import annotations

import json
from pathlib import Path

from agent.core.session import logs_dir


class ToolResultStore:
    def __init__(self, working_dir: str | Path, session_id: str) -> None:
        self.path = logs_dir(working_dir) / f"{session_id}_tools.jsonl"
        self._index: dict[str, str] = {}

    def save(self, tool_use_id: str, tool_name: str, full_result: str) -> None:
        self._index[tool_use_id] = full_result
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    {"tool_use_id": tool_use_id, "tool_name": tool_name, "result": full_result},
                    ensure_ascii=False,
                )
                + "\n"
            )

    def load(self, tool_use_id: str) -> str | None:
        if tool_use_id in self._index:
            return self._index[tool_use_id]
        if not self.path.exists():
            return None
        with self.path.open(encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("tool_use_id") == tool_use_id:
                    return rec.get("result")
        return None
