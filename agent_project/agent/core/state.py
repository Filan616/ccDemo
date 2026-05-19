"""AgentState: mutable session container threaded through the entire loop."""
from __future__ import annotations

import asyncio
import os
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal

from agent.api.types import PermissionMode, SandboxMode


class TodoStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"


@dataclass
class TodoItem:
    id: str
    content: str
    status: TodoStatus = TodoStatus.PENDING
    priority: Literal["high", "medium", "low"] = "medium"
    note: str | None = None


@dataclass
class VerificationState:
    attempts: int = 0
    max_attempts: int = 3
    last_failure_signature: str | None = None
    repeat_count: int = 0
    active: bool = False


def _mode_from_env(var: str, default: str, enum_cls: type[Enum]) -> Any:
    raw = os.getenv(var, default)
    try:
        return enum_cls(raw)
    except ValueError:
        return enum_cls(default)


@dataclass
class AgentState:
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    messages: list[dict[str, Any]] = field(default_factory=list)
    working_dir: str = field(default_factory=os.getcwd)
    model: str = field(
        default_factory=lambda: os.getenv("AGENT_MODEL", "deepseek-chat")
    )
    max_tokens: int = field(default_factory=lambda: int(os.getenv("AGENT_MAX_TOKENS", "8192")))
    permission_mode: PermissionMode = field(
        default_factory=lambda: _mode_from_env("AGENT_PERMISSION_MODE", "prompt", PermissionMode)
    )
    sandbox_mode: SandboxMode = field(
        default_factory=lambda: _mode_from_env("AGENT_SANDBOX", "host", SandboxMode)
    )
    abort_event: asyncio.Event = field(default_factory=asyncio.Event)
    is_sub_agent: bool = False
    parent_state: "AgentState | None" = None
    todo_list: list[TodoItem] = field(default_factory=list)
    verify_on_edit: bool = field(
        default_factory=lambda: os.getenv("AGENT_VERIFY_ON_EDIT", "true").lower() == "true"
    )
    verification: VerificationState = field(default_factory=VerificationState)
    granted_permissions: list[Any] = field(default_factory=list)
    token_count: int = 0
    turn_count: int = 0

    def reset_abort(self) -> None:
        self.abort_event = asyncio.Event()
