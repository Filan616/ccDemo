"""Interrupt handling: abort_event + graceful tool termination."""
from __future__ import annotations

import asyncio

from agent.core.state import AgentState
from agent.utils.logger import get_logger

log = get_logger(__name__)


async def request_interrupt(state: AgentState) -> None:
    """Signal the agent loop to stop at the next safe point."""
    state.abort_event.set()
    log.info("interrupt requested for session %s", state.session_id)


async def wait_for_safe_stop(state: AgentState, timeout: float = 5.0) -> bool:
    """Wait up to `timeout` seconds for the loop to acknowledge the interrupt.

    Returns True if the loop stopped within the timeout.
    """
    try:
        await asyncio.wait_for(_poll_abort(state), timeout=timeout)
        return True
    except asyncio.TimeoutError:
        return False


async def _poll_abort(state: AgentState) -> None:
    while not state.abort_event.is_set():
        await asyncio.sleep(0.05)
