"""Retry policy. Decides whether to inject another retry prompt."""
from __future__ import annotations

from dataclasses import dataclass

from agent.core.state import AgentState
from agent.verification.failure_analyzer import FailureAnalysis


@dataclass
class RetryDecision:
    should_retry: bool
    reason: str
    retry_prompt: str | None = None


_NON_RETRYABLE = {"TimeoutError", "KeyboardInterrupt"}


def decide(state: AgentState, analysis: FailureAnalysis) -> RetryDecision:
    v = state.verification
    v.attempts += 1
    if analysis.error_type in _NON_RETRYABLE:
        return RetryDecision(
            should_retry=False,
            reason=f"non-retryable error: {analysis.error_type}",
        )
    if v.last_failure_signature == analysis.signature:
        v.repeat_count += 1
    else:
        v.repeat_count = 1
        v.last_failure_signature = analysis.signature

    if v.repeat_count >= 2:
        return RetryDecision(
            should_retry=False,
            reason=f"same failure signature seen {v.repeat_count} times",
        )
    if v.attempts >= v.max_attempts:
        return RetryDecision(
            should_retry=False,
            reason=f"max attempts reached ({v.attempts}/{v.max_attempts})",
        )

    prompt = (
        f"Tests failed (attempt {v.attempts}/{v.max_attempts}).\n"
        f"Error type: {analysis.error_type}\n"
        f"Error message: {analysis.error_message}\n"
        f"Location: {analysis.file_path}:{analysis.line_number}\n"
        f"Failed tests: {', '.join(analysis.failed_tests) or '(unknown)'}\n"
        f"Suggested action: {analysis.suggested_action}\n\n"
        f"Traceback excerpt:\n{analysis.traceback}\n\n"
        f"Please analyze the failure and apply a targeted fix."
    )
    return RetryDecision(should_retry=True, reason="retry permitted", retry_prompt=prompt)


def reset(state: AgentState) -> None:
    state.verification.attempts = 0
    state.verification.last_failure_signature = None
    state.verification.repeat_count = 0
    state.verification.active = False
