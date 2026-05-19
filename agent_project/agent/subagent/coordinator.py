"""Coordinator: limits concurrent sub-agents."""
from __future__ import annotations

import asyncio

from agent.subagent.spawner import MAX_CONCURRENT_SUBAGENTS


class SubagentCoordinator:
    def __init__(self, max_concurrent: int = MAX_CONCURRENT_SUBAGENTS) -> None:
        self._sem = asyncio.Semaphore(max_concurrent)
        self._active: int = 0

    async def acquire(self) -> None:
        await self._sem.acquire()
        self._active += 1

    def release(self) -> None:
        self._active -= 1
        self._sem.release()

    @property
    def active_count(self) -> int:
        return self._active
