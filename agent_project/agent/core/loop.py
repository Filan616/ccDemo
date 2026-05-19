"""Core Agent Loop. Streams from the LLM and dispatches tool calls via an executor."""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any, Protocol

from agent.api.client import LLMClient
from agent.api.types import LoopEvent, StreamEvent
from agent.core.errors import AgentError
from agent.core.state import AgentState
from agent.utils.logger import get_logger

log = get_logger(__name__)


class ToolExecutorProtocol(Protocol):
    async def execute_calls(
        self,
        calls: list[dict[str, Any]],
        state: AgentState,
    ) -> list[dict[str, Any]]: ...

    def schemas(self) -> list[dict[str, Any]]: ...


DEFAULT_SYSTEM = (
    "You are a local autonomous AI coding agent running in a terminal environment. "
    "Use tools precisely. Do not fabricate results."
)


async def run_agent_loop(
    user_message: str,
    state: AgentState,
    client: LLMClient,
    executor: ToolExecutorProtocol | None = None,
    system_prompt: str | None = None,
    max_turns: int = 25,
) -> AsyncIterator[LoopEvent]:
    """Main loop. Yields LoopEvent objects.

    - Appends the user message
    - Streams the assistant's reply
    - If the assistant requested tools, executes them via `executor` and loops
    - Stops on no-tool-call, abort, or max_turns
    """
    state.messages.append({"role": "user", "content": user_message})
    system = system_prompt or DEFAULT_SYSTEM

    for _ in range(max_turns):
        if state.abort_event.is_set():
            yield LoopEvent(type="interrupted")
            return
        state.turn_count += 1

        tools_schema = executor.schemas() if executor else None

        text_buf: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        try:
            async for ev in client.stream(
                model=state.model,
                system=system,
                messages=state.messages,
                tools=tools_schema,
                max_tokens=state.max_tokens,
            ):
                async for out in _handle_event(ev, text_buf, tool_calls):
                    yield out
        except AgentError as exc:
            yield LoopEvent(type="error", error=str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            yield LoopEvent(type="error", error=f"{type(exc).__name__}: {exc}")
            return

        assistant_content: list[dict[str, Any]] = []
        if text_buf:
            assistant_content.append({"type": "text", "text": "".join(text_buf)})
        for tc in tool_calls:
            assistant_content.append(
                {
                    "type": "tool_use",
                    "id": tc["id"],
                    "name": tc["name"],
                    "input": tc["input"],
                }
            )
        if assistant_content:
            state.messages.append({"role": "assistant", "content": assistant_content})

        if not tool_calls:
            yield LoopEvent(type="done", text="".join(text_buf))
            return

        if executor is None:
            yield LoopEvent(
                type="error",
                error="Model requested tools but no executor is configured.",
            )
            return

        results = await executor.execute_calls(tool_calls, state)
        # results is a list of {tool_use_id, content, is_error}
        tool_user_msg = {"role": "user", "content": results}
        state.messages.append(tool_user_msg)

        for r in results:
            yield LoopEvent(
                type="tool_end",
                tool_name=r.get("_tool_name"),
                tool_result=str(r.get("content"))[:500],
                error=r.get("_error"),
            )

    yield LoopEvent(type="done", text="Max turns reached.")


async def _handle_event(
    ev: StreamEvent,
    text_buf: list[str],
    tool_calls: list[dict[str, Any]],
) -> AsyncIterator[LoopEvent]:
    if ev.type == "text_delta" and ev.text:
        text_buf.append(ev.text)
        yield LoopEvent(type="text", text=ev.text)
    elif ev.type == "tool_use_start":
        yield LoopEvent(type="tool_start", tool_name=ev.tool_name)
    elif ev.type == "tool_use_end":
        tool_calls.append(
            {"id": ev.tool_id, "name": ev.tool_name, "input": ev.tool_input or {}}
        )
    elif ev.type == "message_stop":
        return
