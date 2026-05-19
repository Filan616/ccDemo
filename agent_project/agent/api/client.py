"""DeepSeek (OpenAI-compatible) streaming client with tool-call support."""
from __future__ import annotations

import json
import os
import uuid
from collections.abc import AsyncIterator
from typing import Any, Protocol

from agent.api.types import StreamEvent
from agent.core.errors import ConfigError
from agent.utils.logger import get_logger

log = get_logger(__name__)


class LLMClient(Protocol):
    """Anything we call as an LLM must expose this async streaming interface."""

    async def stream(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]: ...


def _convert_tools_to_openai(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert Anthropic-style tool schemas to OpenAI function-calling format."""
    out: list[dict[str, Any]] = []
    for t in tools:
        out.append({
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": t.get("input_schema", {"type": "object", "properties": {}}),
            },
        })
    return out


def _convert_messages_to_openai(
    system: str, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Convert Anthropic-style messages to OpenAI chat format."""
    out: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for msg in messages:
        role = msg["role"]
        content = msg.get("content")
        if role == "user" and isinstance(content, str):
            out.append({"role": "user", "content": content})
        elif role == "user" and isinstance(content, list):
            tool_results = [
                b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"
            ]
            if tool_results:
                for tr in tool_results:
                    out.append({
                        "role": "tool",
                        "tool_call_id": tr.get("tool_use_id", ""),
                        "content": str(tr.get("content", "")),
                    })
            else:
                text_parts = []
                for b in content:
                    if isinstance(b, dict) and "text" in b:
                        text_parts.append(b["text"])
                    elif isinstance(b, str):
                        text_parts.append(b)
                if text_parts:
                    out.append({"role": "user", "content": "\n".join(text_parts)})
        elif role == "assistant" and isinstance(content, str):
            out.append({"role": "assistant", "content": content})
        elif role == "assistant" and isinstance(content, list):
            text_parts = []
            tool_calls = []
            for b in content:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text":
                    text_parts.append(b.get("text", ""))
                elif b.get("type") == "tool_use":
                    tool_calls.append({
                        "id": b["id"],
                        "type": "function",
                        "function": {
                            "name": b["name"],
                            "arguments": json.dumps(b.get("input", {}), ensure_ascii=False),
                        },
                    })
            assistant_msg: dict[str, Any] = {"role": "assistant"}
            if text_parts:
                assistant_msg["content"] = "\n".join(text_parts)
            else:
                assistant_msg["content"] = None
            if tool_calls:
                assistant_msg["tool_calls"] = tool_calls
            out.append(assistant_msg)
    return out


class DeepSeekClient:
    """OpenAI-compatible streaming client for DeepSeek API."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        key = api_key or os.getenv("DEEPSEEK_API_KEY")
        if not key:
            raise ConfigError(
                "DEEPSEEK_API_KEY is not set. Add it to .env or export it."
            )
        self._base_url = base_url or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        self._timeout = timeout
        try:
            from openai import AsyncOpenAI
        except ImportError as exc:
            raise ConfigError(
                "openai SDK not installed. Run: pip install openai>=1.0"
            ) from exc
        self._client = AsyncOpenAI(api_key=key, base_url=self._base_url, timeout=timeout)

    async def stream(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]:
        oai_messages = _convert_messages_to_openai(system, messages)
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": oai_messages,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if tools:
            kwargs["tools"] = _convert_tools_to_openai(tools)

        # tool_call accumulators: index -> {id, name, args_buf}
        tc_accum: dict[int, dict[str, Any]] = {}

        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                response = await self._client.chat.completions.create(**kwargs)
                async for chunk in response:
                    choice = chunk.choices[0] if chunk.choices else None
                    if choice is None:
                        continue
                    delta = choice.delta
                    if delta is None:
                        continue

                    # Text content
                    if delta.content:
                        yield StreamEvent(type="text_delta", text=delta.content)

                    # Tool calls (streamed incrementally)
                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            idx = tc.index
                            if idx not in tc_accum:
                                tc_id = tc.id or f"call_{uuid.uuid4().hex[:8]}"
                                tc_name = tc.function.name if tc.function else ""
                                tc_accum[idx] = {
                                    "id": tc_id,
                                    "name": tc_name,
                                    "args_buf": "",
                                }
                                if tc_name:
                                    yield StreamEvent(
                                        type="tool_use_start",
                                        tool_id=tc_id,
                                        tool_name=tc_name,
                                    )
                            if tc.function and tc.function.arguments:
                                tc_accum[idx]["args_buf"] += tc.function.arguments

                    # Finish reason
                    if choice.finish_reason is not None:
                        # Emit all accumulated tool calls
                        for _idx in sorted(tc_accum.keys()):
                            entry = tc_accum[_idx]
                            raw_args = entry["args_buf"]
                            try:
                                parsed = json.loads(raw_args) if raw_args else {}
                            except json.JSONDecodeError:
                                parsed = {"_parse_error": True, "raw": raw_args[:200]}
                            yield StreamEvent(
                                type="tool_use_end",
                                tool_id=entry["id"],
                                tool_name=entry["name"],
                                tool_input=parsed,
                            )
                        tc_accum.clear()

                yield StreamEvent(type="message_stop")
                return
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                log.warning("DeepSeek stream attempt %s failed: %s", attempt + 1, exc)
        raise ConfigError(f"DeepSeek stream failed after 3 attempts: {last_exc}")
