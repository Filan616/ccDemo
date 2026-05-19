"""Integration helper: run tests + analyze + decide retry in one call.

Wired into the executor via PostToolUse hook in Phase 11. For now expose a
verify_after_edit() helper that callers can invoke explicitly.
"""
from __future__ import annotations

from dataclasses import dataclass

from agent.core.state import AgentState
from agent.verification.failure_analyzer import FailureAnalysis, analyze
from agent.verification.retry_policy import RetryDecision, decide, reset
from agent.verification.test_runner import TestRunResult, run_tests


@dataclass
class VerifyOutcome:
    test_result: TestRunResult
    analysis: FailureAnalysis | None
    retry: RetryDecision | None


async def verify_after_edit(state: AgentState) -> VerifyOutcome:
    if not state.verify_on_edit:
        return VerifyOutcome(
            test_result=TestRunResult("(skipped)", "", 0, "verify_on_edit disabled", ""),
            analysis=None,
            retry=None,
        )
    state.verification.active = True
    result = await run_tests(state.working_dir)
    if result.passed:
        reset(state)
        return VerifyOutcome(test_result=result, analysis=None, retry=None)
    analysis = analyze(result.stdout, result.stderr)
    retry = decide(state, analysis)
    return VerifyOutcome(test_result=result, analysis=analysis, retry=retry)
