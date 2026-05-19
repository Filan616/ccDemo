"""Slash commands: /help, /mode, /tools, /todo, /compact, /cost, /exit, etc."""
from __future__ import annotations

from typing import Any

from agent.api.types import PermissionMode, SandboxMode
from agent.cli.renderer import console, print_info
from agent.core.state import AgentState
from agent.memory.compaction import compact_messages


def handle_slash(line: str, state: AgentState) -> bool:
    """Handle a slash command. Returns True if handled (no LLM call needed)."""
    parts = line.strip().split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    handlers: dict[str, Any] = {
        "/help": _help,
        "/mode": _mode,
        "/sandbox": _sandbox,
        "/tools": _tools,
        "/todo": _todo,
        "/compact": _compact,
        "/cost": _cost,
        "/exit": _exit,
        "/quit": _exit,
        "/diff": _diff,
        "/interrupt": _interrupt,
    }
    fn = handlers.get(cmd)
    if fn is None:
        print_info(f"unknown command: {cmd}. Try /help")
        return True
    fn(state, arg)
    return True


def _help(state: AgentState, arg: str) -> None:
    console.print(
        "[bold]Commands:[/]\n"
        "  /help         this help\n"
        "  /mode <m>     change permission mode (readonly/workspace/prompt/danger/allow)\n"
        "  /sandbox <m>  change sandbox (host/worktree/docker)\n"
        "  /tools        list registered tools\n"
        "  /todo         show TodoList\n"
        "  /compact      compact context\n"
        "  /cost         show token/cost estimate\n"
        "  /diff         show git diff (if in git repo)\n"
        "  /interrupt    interrupt current task\n"
        "  /exit         quit"
    )


def _mode(state: AgentState, arg: str) -> None:
    if not arg:
        print_info(f"current mode: {state.permission_mode.value}")
        return
    try:
        state.permission_mode = PermissionMode(arg.strip())
        print_info(f"mode → {state.permission_mode.value}")
    except ValueError:
        print_info(f"invalid mode: {arg}")


def _sandbox(state: AgentState, arg: str) -> None:
    if not arg:
        print_info(f"current sandbox: {state.sandbox_mode.value}")
        return
    try:
        state.sandbox_mode = SandboxMode(arg.strip())
        print_info(f"sandbox → {state.sandbox_mode.value}")
    except ValueError:
        print_info(f"invalid sandbox: {arg}")


def _tools(state: AgentState, arg: str) -> None:
    from agent.tools.executor import register_builtin_tools
    from agent.tools.registry import ToolRegistry
    reg = ToolRegistry()
    register_builtin_tools(reg)
    for t in reg.all():
        console.print(f"  {t.name:20} {t.required_permission:15} safe={t.is_concurrent_safe}")


def _todo(state: AgentState, arg: str) -> None:
    if not state.todo_list:
        print_info("(no todos)")
        return
    for t in state.todo_list:
        console.print(f"  [{t.status.value}] {t.content}")


def _compact(state: AgentState, arg: str) -> None:
    saved = compact_messages(state)
    print_info(f"compacted context (~{saved} tokens freed)")


def _cost(state: AgentState, arg: str) -> None:
    from agent.memory.compaction import messages_token_estimate
    tokens = messages_token_estimate(state.messages)
    print_info(f"turns={state.turn_count} est_tokens={tokens}")


def _diff(state: AgentState, arg: str) -> None:
    import subprocess
    r = subprocess.run(["git", "diff", "--stat"], cwd=state.working_dir, capture_output=True, text=True)
    console.print(r.stdout or "(no changes)")


def _exit(state: AgentState, arg: str) -> None:
    raise SystemExit(0)


def _interrupt(state: AgentState, arg: str) -> None:
    state.abort_event.set()
    print_info("interrupt signal sent")
