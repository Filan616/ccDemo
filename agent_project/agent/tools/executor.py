"""Tool executor: gates calls, runs them, compresses results, logs."""
from __future__ import annotations

import asyncio
import time
from typing import Any

from agent.core.errors import PermissionDeniedError
from agent.core.session import tool_log_path
from agent.core.state import AgentState
from agent.tools.bash import command_is_write
from agent.tools.registry import ToolRegistry
from agent.tools.result_compressor import compress_tool_result
from agent.utils.logger import get_logger, jsonl_append

log = get_logger(__name__)


class ToolExecutor:
    """Concurrent-aware executor. Gathers safe tools in parallel, serializes unsafe ones."""

    def __init__(
        self,
        registry: ToolRegistry,
        permission_engine: Any | None = None,
        hook_engine: Any | None = None,
    ) -> None:
        self.registry = registry
        self.permission_engine = permission_engine
        self.hook_engine = hook_engine

    def schemas(self) -> list[dict[str, Any]]:
        return self.registry.schemas()

    async def execute_calls(
        self,
        calls: list[dict[str, Any]],
        state: AgentState,
    ) -> list[dict[str, Any]]:
        """Group sequential safe calls for gather, flush on first unsafe."""
        results: list[dict[str, Any]] = [None] * len(calls)  # type: ignore[list-item]
        batch: list[tuple[int, dict[str, Any]]] = []

        async def _flush_batch() -> None:
            if not batch:
                return
            tasks = [self._execute_one(c, state) for _, c in batch]
            batch_results = await asyncio.gather(*tasks)
            for (idx, _), res in zip(batch, batch_results):
                results[idx] = res
            batch.clear()

        for i, call in enumerate(calls):
            if self._is_concurrent_safe(call):
                batch.append((i, call))
            else:
                await _flush_batch()
                results[i] = await self._execute_one(call, state)

        await _flush_batch()
        return results

    def _is_concurrent_safe(self, call: dict[str, Any]) -> bool:
        tool = self.registry.get(call.get("name", ""))
        if tool is None:
            return False
        if tool.name == "bash":
            return not command_is_write(call.get("input", {}).get("command", ""))
        return tool.is_concurrent_safe

    async def _execute_one(
        self,
        call: dict[str, Any],
        state: AgentState,
    ) -> dict[str, Any]:
        tool_id = call["id"]
        name = call["name"]
        input_data = call.get("input") or {}
        tool = self.registry.get(name)
        if tool is None:
            return self._error_result(tool_id, name, f"unknown tool: {name}")

        # Permission gate
        if self.permission_engine is not None:
            try:
                await self.permission_engine.check(tool, input_data, state)
            except PermissionDeniedError as exc:
                return self._error_result(tool_id, name, f"permission denied: {exc}")

        # Pre hook
        if self.hook_engine is not None:
            blocked = await self.hook_engine.fire("PreToolUse", tool=tool, input=input_data, state=state)
            if blocked:
                return self._error_result(tool_id, name, f"blocked by hook: {blocked}")

        t0 = time.perf_counter()
        ok = True
        err: str | None = None
        try:
            raw = await tool.execute(input_data, state)
        except Exception as exc:  # noqa: BLE001
            ok = False
            err = f"{type(exc).__name__}: {exc}"
            raw = f"TOOL ERROR: {err}"
        duration_ms = (time.perf_counter() - t0) * 1000
        compressed = compress_tool_result(name, raw)

        # Log
        try:
            jsonl_append(
                tool_log_path(state.working_dir, state.session_id),
                {
                    "session_id": state.session_id,
                    "tool_name": name,
                    "input_preview": str(input_data)[:300],
                    "result_preview": compressed[:300],
                    "duration_ms": round(duration_ms, 2),
                    "ok": ok,
                    "error": err,
                },
            )
        except Exception:  # noqa: BLE001
            log.exception("tool log write failed")

        # Post hook
        if self.hook_engine is not None:
            try:
                await self.hook_engine.fire(
                    "PostToolUse" if ok else "PostToolUseFail",
                    tool=tool, input=input_data, result=raw, state=state,
                )
            except Exception:  # noqa: BLE001
                log.exception("post hook failed")

        return {
            "type": "tool_result",
            "tool_use_id": tool_id,
            "content": compressed,
            "is_error": not ok,
            "_tool_name": name,
            "_error": err,
        }

    def _error_result(self, tool_id: str, name: str, msg: str) -> dict[str, Any]:
        return {
            "type": "tool_result",
            "tool_use_id": tool_id,
            "content": f"ERROR: {msg}",
            "is_error": True,
            "_tool_name": name,
            "_error": msg,
        }


def register_builtin_tools(registry: ToolRegistry) -> None:
    """Register the full toolset."""
    from agent.tools.agent_tool import AGENT_TASK
    from agent.tools.bash import BASH
    from agent.tools.code_index_tools import (
        DEPENDENCY_TRACE,
        FIND_SYMBOL,
        FIND_USAGES,
        REPO_MAP,
    )
    from agent.tools.edit import EDIT_FILE_AST, EDIT_FILE_DIFF, EDIT_FILE_STR
    from agent.tools.fs import GLOB_FILES, LIST_DIR, READ_FILE, WRITE_FILE
    from agent.tools.search import SEARCH_FILES
    from agent.tools.todo import TODO_READ, TODO_WRITE
    from agent.tools.web import WEB_FETCH

    tools = (
        READ_FILE, WRITE_FILE, LIST_DIR, GLOB_FILES, SEARCH_FILES, WEB_FETCH, BASH,
        REPO_MAP, FIND_SYMBOL, FIND_USAGES, DEPENDENCY_TRACE,
        EDIT_FILE_DIFF, EDIT_FILE_STR, EDIT_FILE_AST,
        TODO_READ, TODO_WRITE,
        AGENT_TASK,
    )
    for t in tools:
        if registry.get(t.name) is None:
            registry.register(t)
