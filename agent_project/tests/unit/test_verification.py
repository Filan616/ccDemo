"""Phase 7 verification tests."""
from __future__ import annotations

from pathlib import Path

import pytest

from agent.core.state import AgentState
from agent.verification.failure_analyzer import analyze
from agent.verification.retry_policy import decide, reset
from agent.verification.test_runner import detect_framework, run_tests


def test_detect_framework_pytest(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("")
    fw, cmd = detect_framework(tmp_path)
    assert fw == "pytest"
    assert "pytest" in " ".join(cmd)


def test_detect_framework_node(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{}")
    fw, _ = detect_framework(tmp_path)
    assert fw == "jest"


def test_analyze_assertion_error() -> None:
    out = (
        "FAILED tests/test_a.py::test_x\n"
        "Traceback (most recent call last):\n"
        '  File "tests/test_a.py", line 12, in test_x\n'
        "    assert 1 == 2\n"
        "AssertionError: bad math\n"
    )
    a = analyze(out, "")
    assert a.error_type == "AssertionError"
    assert a.file_path == "tests/test_a.py"
    assert a.line_number == 12
    assert "tests/test_a.py::test_x" in a.failed_tests


def test_retry_caps_attempts() -> None:
    state = AgentState()
    state.verification.max_attempts = 3
    a = analyze(
        "Traceback (most recent call last):\n"
        '  File "x.py", line 1, in y\n'
        "AssertionError: e\n",
        "",
    )
    d1 = decide(state, a)
    d2 = decide(state, a)  # same signature -> repeat_count=2 -> stop
    assert d1.should_retry is True
    assert d2.should_retry is False


def test_retry_max_attempts() -> None:
    state = AgentState()
    state.verification.max_attempts = 2
    # different signatures each time
    for i in range(3):
        a = analyze(
            f"Traceback (most recent call last):\n"
            f'  File "x.py", line {i}, in y\n'
            f"AssertionError: msg{i}\n",
            "",
        )
        d = decide(state, a)
        if i < 1:
            assert d.should_retry is True
    # third call should be capped
    assert state.verification.attempts >= state.verification.max_attempts


def test_reset() -> None:
    state = AgentState()
    state.verification.attempts = 5
    state.verification.last_failure_signature = "abc"
    reset(state)
    assert state.verification.attempts == 0
    assert state.verification.last_failure_signature is None


@pytest.mark.asyncio
async def test_run_tests_passes(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_pass.py").write_text("def test_ok():\n    assert True\n")
    (tmp_path / "pyproject.toml").write_text("")
    r = await run_tests(tmp_path, timeout=60.0)
    assert r.passed


@pytest.mark.asyncio
async def test_run_tests_fails(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_fail.py").write_text("def test_no():\n    assert False\n")
    (tmp_path / "pyproject.toml").write_text("")
    r = await run_tests(tmp_path, timeout=60.0)
    assert not r.passed
