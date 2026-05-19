"""Crude token counting. Replaces with tiktoken/anthropic.count_tokens later."""
from __future__ import annotations


def estimate_tokens(text: str) -> int:
    """4-chars-per-token heuristic. Good enough for budgeting."""
    if not text:
        return 0
    return max(1, len(text) // 4)
