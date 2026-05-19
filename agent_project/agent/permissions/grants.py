"""Fine-grained PermissionGrant + fingerprint helpers."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import Enum
from typing import Any


class GrantScope(str, Enum):
    ONCE = "once"
    SESSION = "session"


@dataclass(frozen=True)
class PermissionGrant:
    tool_name: str
    fingerprint: str
    scope: GrantScope
    path_scope: str | None = None  # only meaningful for write-style tools
    domain_scope: str | None = None  # only meaningful for web_fetch


def make_fingerprint(tool_name: str, tool_input: dict[str, Any]) -> str:
    """Stable hash of (tool_name + canonical input JSON)."""
    normalized = json.dumps(tool_input, ensure_ascii=False, sort_keys=True)
    raw = f"{tool_name}:{normalized}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def grant_matches(grant: PermissionGrant, tool_name: str, fingerprint: str) -> bool:
    if grant.tool_name != tool_name:
        return False
    if grant.scope == GrantScope.ONCE:
        # ONCE grants are consumed elsewhere; ignore here.
        return False
    return grant.fingerprint == fingerprint
