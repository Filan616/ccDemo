"""Hook engine: register callbacks, fire events, log to JSONL."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any

from agent.hooks.events import HookEvent
from agent.utils.logger import get_logger

log = get_logger(__name__)

HookCallback = Callable[..., Awaitable[str | None]]


class HookEngine:
    """Manages lifecycle hooks. Callbacks return None to pass, or a string to block (PreToolUse)."""

    def __init__(self) -> None:
        self._hooks: dict[str, list[HookCallback]] = defaultdict(list)

    def on(self, event: str | HookEvent, callback: HookCallback) -> None:
        key = event.value if isinstance(event, HookEvent) else event
        self._hooks[key].append(callback)

    async def fire(self, event: str | HookEvent, **kwargs: Any) -> str | None:
        """Fire all hooks for `event`. Returns first non-None result (blocking reason)."""
        key = event.value if isinstance(event, HookEvent) else event
        for cb in self._hooks.get(key, []):
            try:
                result = await cb(**kwargs)
                if result is not None:
                    return result
            except Exception as exc:  # noqa: BLE001
                log.warning("hook %s raised %s: %s (non-fatal)", key, type(exc).__name__, exc)
        return None
