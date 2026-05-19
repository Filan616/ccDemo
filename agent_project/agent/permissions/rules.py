"""Static permission rules per mode. Maps required_permission -> decision."""
from __future__ import annotations

from typing import Literal

from agent.api.types import PermissionMode

Decision = Literal["allow", "deny", "prompt"]


# Per-mode default behavior for each required_permission category.
RULES: dict[PermissionMode, dict[str, Decision]] = {
    PermissionMode.READONLY: {
        "readonly": "allow",
        "external_read": "allow",
        "workspace_write": "deny",
        "shell": "deny",
        "subagent": "deny",
    },
    PermissionMode.WORKSPACE: {
        "readonly": "allow",
        "external_read": "allow",
        "workspace_write": "allow",
        "shell": "deny",
        "subagent": "prompt",
    },
    PermissionMode.PROMPT: {
        "readonly": "allow",
        "external_read": "prompt",
        "workspace_write": "prompt",
        "shell": "prompt",
        "subagent": "prompt",
    },
    PermissionMode.DANGER: {
        "readonly": "allow",
        "external_read": "allow",
        "workspace_write": "allow",
        "shell": "allow",  # but absolute blocks still apply
        "subagent": "allow",
    },
    PermissionMode.ALLOW: {
        "readonly": "allow",
        "external_read": "allow",
        "workspace_write": "allow",
        "shell": "allow",
        "subagent": "allow",
    },
}


def static_decision(mode: PermissionMode, required: str) -> Decision:
    return RULES.get(mode, {}).get(required, "prompt")
