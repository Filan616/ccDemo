"""Core API/loop type definitions."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal


class PermissionMode(str, Enum):
    READONLY = "readonly"
    WORKSPACE = "workspace"
    PROMPT = "prompt"
    DANGER = "danger"
    ALLOW = "allow"


class SandboxMode(str, Enum):
    HOST = "host"
    WORKTREE = "worktree"
    DOCKER = "docker"


@dataclass(frozen=True)
class StreamEvent:
    type: Literal["text_delta", "tool_use_start", "tool_use_end", "message_stop"]
    text: str | None = None
    tool_id: str | None = None
    tool_name: str | None = None
    tool_input: dict[str, Any] | None = None


@dataclass(frozen=True)
class LoopEvent:
    type: Literal["text", "tool_start", "tool_end", "error", "done", "interrupted"]
    text: str | None = None
    tool_name: str | None = None
    tool_result: str | None = None
    error: str | None = None
