"""8-segment context compaction.

Segments preserved:
1. System Prompt (caller injects)        — kept whole, NOT in messages list
2. Memory / CLAUDE.md                    — kept whole (in system prompt)
3. Original Task                         — first user message
4. Key Decisions                         — short summary string (we don't run an LLM here)
5. Error History                         — recent up to 20 tool errors
6. TodoList                              — kept by AgentState (already short)
7. Recent Messages                       — last 10 messages verbatim
8. Current Tool Results                  — current turn's tool_use_ids, full text
"""
from __future__ import annotations

from typing import Any

from agent.core.state import AgentState
from agent.utils.tokens import estimate_tokens

RECENT_KEEP = 10
ERROR_KEEP = 20
TURN_THRESHOLD = 30


def messages_token_estimate(messages: list[dict[str, Any]]) -> int:
    n = 0
    for m in messages:
        c = m.get("content")
        if isinstance(c, str):
            n += estimate_tokens(c)
        elif isinstance(c, list):
            for blk in c:
                if isinstance(blk, dict):
                    n += estimate_tokens(str(blk.get("text", ""))[:2000])
                    n += estimate_tokens(str(blk.get("content", ""))[:2000])
    return n


def should_compact(state: AgentState, budget_tokens: int = 100_000) -> bool:
    if state.turn_count >= TURN_THRESHOLD:
        return True
    return messages_token_estimate(state.messages) > int(budget_tokens * 0.8)


def _extract_first_user(messages: list[dict[str, Any]]) -> dict[str, Any] | None:
    for m in messages:
        if m.get("role") == "user":
            return m
    return None


def _extract_errors(messages: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    for m in messages:
        if m.get("role") != "user":
            continue
        c = m.get("content")
        if not isinstance(c, list):
            continue
        for blk in c:
            if isinstance(blk, dict) and blk.get("type") == "tool_result" and blk.get("is_error"):
                errors.append(str(blk.get("content"))[:300])
    return errors[-ERROR_KEEP:]


def compact_messages(state: AgentState) -> int:
    """Rewrites state.messages into the compacted form. Returns tokens saved (estimate)."""
    before = messages_token_estimate(state.messages)
    if len(state.messages) <= RECENT_KEEP + 1:
        return 0

    first_user = _extract_first_user(state.messages)
    errors = _extract_errors(state.messages)
    recent = state.messages[-RECENT_KEEP:]

    summary_lines: list[str] = ["[Context compacted]"]
    if errors:
        summary_lines.append(f"Recent errors ({len(errors)}):")
        summary_lines.extend(f"- {e}" for e in errors[-5:])
    summary_lines.append(f"Total turns so far: {state.turn_count}")

    summary_msg = {
        "role": "user",
        "content": "\n".join(summary_lines)
        + "\n\n[Original task preserved below; intermediate turns elided.]",
    }

    new_messages: list[dict[str, Any]] = []
    if first_user is not None and first_user not in recent:
        new_messages.append(first_user)
    new_messages.append(summary_msg)
    new_messages.extend(recent)
    state.messages = new_messages
    after = messages_token_estimate(state.messages)
    return max(0, before - after)
