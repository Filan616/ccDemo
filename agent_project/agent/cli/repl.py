"""Interactive REPL: reads user input, dispatches to agent loop or slash commands."""
from __future__ import annotations

import asyncio
import signal
from typing import Any

from agent.api.client import DeepSeekClient
from agent.cli.commands import handle_slash
from agent.cli.renderer import (
    console,
    print_banner,
    print_error,
    print_info,
    print_text_delta,
    print_text_done,
    print_tool_end,
    print_tool_start,
)
from agent.core.loop import run_agent_loop
from agent.core.state import AgentState
from agent.hooks.engine import HookEngine
from agent.memory.context import build_system_prompt
from agent.permissions.engine import PermissionEngine
from agent.runtime.checkpoint import save_checkpoint
from agent.tools.executor import ToolExecutor, register_builtin_tools
from agent.tools.registry import ToolRegistry
from agent.utils.config import load_env


async def _ask_user_permission(tool: Any, tool_input: Any, state: Any) -> str:
    """Terminal-based permission reviewer."""
    console.print(
        f"\n[yellow]Permission required:[/] {tool.name}\n"
        f"  input: {str(tool_input)[:200]}\n"
        f"  [1] Allow once  [2] Allow for session  [3] Deny"
    )
    while True:
        try:
            choice = await asyncio.get_event_loop().run_in_executor(None, lambda: input("  > "))
        except (EOFError, KeyboardInterrupt):
            return "deny"
        if choice.strip() == "1":
            return "once"
        if choice.strip() == "2":
            return "session"
        if choice.strip() == "3":
            return "deny"


async def repl() -> None:
    load_env()
    state = AgentState()
    registry = ToolRegistry()
    register_builtin_tools(registry)
    hook_engine = HookEngine()
    permission_engine = PermissionEngine(reviewer=_ask_user_permission)
    executor = ToolExecutor(registry, permission_engine=permission_engine, hook_engine=hook_engine)

    try:
        client = DeepSeekClient()
    except Exception as exc:
        print_error(str(exc))
        return

    print_banner(state.permission_mode.value, state.sandbox_mode.value, state.session_id)

    def _sigint_handler(*_: Any) -> None:
        state.abort_event.set()
        print_info("\n[interrupt] finishing current step...")

    signal.signal(signal.SIGINT, _sigint_handler)

    while True:
        try:
            user_input = await asyncio.get_event_loop().run_in_executor(
                None, lambda: console.input("[bold blue]agent>[/] ")
            )
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input.strip():
            continue
        if user_input.strip().startswith("/"):
            try:
                handle_slash(user_input.strip(), state)
            except SystemExit:
                break
            continue

        state.reset_abort()
        system = build_system_prompt(state)
        async for ev in run_agent_loop(user_input, state, client, executor, system_prompt=system):
            if ev.type == "text" and ev.text:
                print_text_delta(ev.text)
            elif ev.type == "tool_start":
                print_tool_start(ev.tool_name or "?")
            elif ev.type == "tool_end":
                print_tool_end(ev.tool_name or "?", ev.tool_result or "")
            elif ev.type == "error":
                print_error(ev.error or "unknown error")
            elif ev.type == "interrupted":
                print_info("[interrupted] saving checkpoint...")
                save_checkpoint(state)
            elif ev.type == "done":
                print_text_done()

    print_info("goodbye.")
