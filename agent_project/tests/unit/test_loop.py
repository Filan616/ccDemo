"""Phase 2 tests using a FakeLLMClient — no network."""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest

from agent.api.types import StreamEvent
from agent.core.errors import ConfigError
from agent.core.loop import run_agent_loop
from agent.core.state import AgentState


class FakeLLM:
    """Yields canned StreamEvents. Tracks call count."""

    def __init__(self, scripts: list[list[StreamEvent]]) -> None:
        self.scripts = scripts
        self.idx = 0

    async def stream(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]:
        if self.idx >= len(self.scripts):
            yield StreamEvent(type="text_delta", text="")
            yield StreamEvent(type="message_stop")
            return
        for ev in self.scripts[self.idx]:
            yield ev
        self.idx += 1


@pytest.mark.asyncio
async def test_loop_pure_text() -> None:
    """No tools requested → loop ends with done."""
    fake = FakeLLM(
        [
            [
                StreamEvent(type="text_delta", text="Hello"),
                StreamEvent(type="text_delta", text=" world"),
                StreamEvent(type="message_stop"),
            ]
        ]
    )
    state = AgentState()
    events = []
    async for ev in run_agent_loop("hi", state, fake):
        events.append(ev)
    types = [e.type for e in events]
    assert "done" in types
    text_pieces = [e.text for e in events if e.type == "text"]
    assert "".join(p or "" for p in text_pieces) == "Hello world"


@pytest.mark.asyncio
async def test_loop_abort() -> None:
    """abort_event.set() before loop → immediate interrupted."""
    fake = FakeLLM([[StreamEvent(type="message_stop")]])
    state = AgentState()
    state.abort_event.set()
    events = []
    async for ev in run_agent_loop("hi", state, fake):
        events.append(ev)
    assert any(e.type == "interrupted" for e in events)


def test_deepseek_client_missing_key(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    from agent.api.client import DeepSeekClient

    with pytest.raises(ConfigError):
        DeepSeekClient()


@pytest.mark.asyncio
async def test_loop_no_executor_tool_call_error() -> None:
    """Model asks for a tool but no executor → loop yields error."""
    fake = FakeLLM(
        [
            [
                StreamEvent(type="tool_use_start", tool_id="t1", tool_name="x"),
                StreamEvent(
                    type="tool_use_end",
                    tool_id="t1",
                    tool_name="x",
                    tool_input={"a": 1},
                ),
                StreamEvent(type="message_stop"),
            ]
        ]
    )
    state = AgentState()
    events = []
    async for ev in run_agent_loop("hi", state, fake):
        events.append(ev)
    assert any(e.type == "error" for e in events)
