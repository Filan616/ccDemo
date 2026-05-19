"""bash tool with hardened command blocklist and write-detection."""
from __future__ import annotations

import asyncio
import re
import shlex
from typing import Any

from agent.core.state import AgentState
from agent.tools.base import AgentTool

# Absolute-block patterns. These NEVER execute, regardless of permission mode.
ABSOLUTE_BLOCK: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p) for p in [
        r"\brm\s+-[rRf]+\s+/(?:\s|$)",
        r"\brm\s+-[rRf]+\s+\*",
        r"\bmkfs(\.|\s)",
        r"\bdd\s+.*of=/dev/",
        r":\(\)\s*\{\s*:\|:\&\s*\}\s*;\s*:",
        r"\bshutdown\b",
        r"\breboot\b",
        r"\bhalt\b",
        r"\bsudo\b",
        r"\bchmod\s+-R\s+777\b",
        r"\bcurl\b[^|]*\|\s*(bash|sh)\b",
        r"\bwget\b[^|]*\|\s*(bash|sh)\b",
        r">\s*/dev/sd[a-z]",
    ]
)

# Tokens that indicate a write operation (used for concurrency scheduling).
WRITE_TOKENS: frozenset[str] = frozenset(
    {"rm", "mv", "cp", "touch", "mkdir", "rmdir", "chmod", "chown",
     "tee", "pip", "npm", "yarn", "pnpm", "git", "make", "cargo", "go"}
)


def is_command_blocked(cmd: str) -> str | None:
    """Return reason string if blocked, else None."""
    for rx in ABSOLUTE_BLOCK:
        if rx.search(cmd):
            return f"Blocked by safety rule: pattern {rx.pattern!r}"
    return None


def command_is_write(cmd: str) -> bool:
    """Heuristic: does this shell command mutate files / state?"""
    if ">" in cmd or ">>" in cmd:
        return True
    try:
        tokens = shlex.split(cmd, posix=True)
    except ValueError:
        return True  # unparseable → treat as unsafe
    for tok in tokens:
        base = tok.split("/")[-1]
        if base in WRITE_TOKENS:
            # special-case read-only git subcommands
            if base == "git" and len(tokens) > 1 and tokens[tokens.index(tok) + 1] in {
                "status", "log", "diff", "show", "branch", "config", "remote"
            }:
                return False
            return True
    return False


async def _bash(input: dict[str, Any], state: AgentState) -> str:
    command: str = input["command"]
    timeout = float(input.get("timeout", 30.0))
    reason = is_command_blocked(command)
    if reason:
        return f"REFUSED: {reason}"
    proc = await asyncio.create_subprocess_shell(
        command,
        cwd=state.working_dir,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return f"TIMEOUT after {timeout}s for command: {command}"
    rc = proc.returncode
    out = (stdout or b"").decode("utf-8", errors="replace")
    err = (stderr or b"").decode("utf-8", errors="replace")
    parts = [f"$ {command}", f"exit={rc}"]
    if out:
        parts.append("--- stdout ---")
        parts.append(out)
    if err:
        parts.append("--- stderr ---")
        parts.append(err)
    return "\n".join(parts)


BASH = AgentTool(
    name="bash",
    description="Execute a shell command in the workspace. Subject to absolute safety blocks.",
    input_schema={
        "type": "object",
        "properties": {
            "command": {"type": "string"},
            "timeout": {"type": "number", "default": 30.0},
        },
        "required": ["command"],
    },
    required_permission="shell",
    is_concurrent_safe=False,  # the scheduler upgrades read-only commands later
    mutates_workspace=True,
    execute=_bash,
)
