"""Command queue: user can enqueue messages while the agent is running."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass
class UserCommand:
    text: str
    is_interrupt: bool = False


class CommandQueue:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[UserCommand] = asyncio.Queue()

    async def put(self, cmd: UserCommand) -> None:
        await self._queue.put(cmd)

    def put_nowait(self, cmd: UserCommand) -> None:
        self._queue.put_nowait(cmd)

    async def get(self) -> UserCommand:
        return await self._queue.get()

    def empty(self) -> bool:
        return self._queue.empty()

    def drain(self) -> list[UserCommand]:
        items: list[UserCommand] = []
        while not self._queue.empty():
            try:
                items.append(self._queue.get_nowait())
            except asyncio.QueueEmpty:
                break
        return items
