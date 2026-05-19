"""Failure analyzer: extracts a structured signature for retry decisions."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass


@dataclass
class FailureAnalysis:
    error_type: str
    error_message: str
    file_path: str | None
    line_number: int | None
    traceback: str
    failed_tests: list[str]
    suggested_action: str
    signature: str


_TRACEBACK_BLOCK = re.compile(
    r"Traceback \(most recent call last\):\n(.*?)(?:\n\S|$)", re.DOTALL
)
_FILE_LINE = re.compile(r'File "([^"]+)", line (\d+)')
_ERROR_LINE = re.compile(r"^(\w+Error|AssertionError):\s*(.*)$", re.MULTILINE)
_FAILED_TEST = re.compile(r"^FAILED (\S+)", re.MULTILINE)


def analyze(stdout: str, stderr: str) -> FailureAnalysis:
    text = (stdout or "") + "\n" + (stderr or "")
    tb_match = _TRACEBACK_BLOCK.search(text)
    traceback = tb_match.group(0) if tb_match else ""

    file_path: str | None = None
    line_number: int | None = None
    if traceback:
        last_loc = list(_FILE_LINE.finditer(traceback))
        if last_loc:
            file_path = last_loc[-1].group(1)
            line_number = int(last_loc[-1].group(2))

    err_match = list(_ERROR_LINE.finditer(text))
    error_type = err_match[-1].group(1) if err_match else "TestFailure"
    error_message = err_match[-1].group(2) if err_match else ""

    failed_tests = [m.group(1) for m in _FAILED_TEST.finditer(text)]

    sig_seed = (
        f"{error_type}|{file_path}|{line_number}|"
        f"{error_message[:120]}|{','.join(sorted(failed_tests)[:5])}"
    )
    signature = hashlib.sha256(sig_seed.encode("utf-8")).hexdigest()[:16]

    suggested = _suggest(error_type, error_message)
    return FailureAnalysis(
        error_type=error_type,
        error_message=error_message,
        file_path=file_path,
        line_number=line_number,
        traceback=traceback[:2000],
        failed_tests=failed_tests[:20],
        suggested_action=suggested,
        signature=signature,
    )


def _suggest(error_type: str, message: str) -> str:
    if error_type == "ImportError" or "ModuleNotFoundError" in error_type:
        return "Missing import — add the import or install the dependency."
    if error_type == "AssertionError":
        return "Assertion failed — re-check the implementation against the test expectation."
    if error_type == "TypeError":
        return "Type mismatch — review function signatures and call sites."
    if error_type == "AttributeError":
        return "Attribute missing — check spelling or refactor target object."
    return "Inspect the traceback and adjust the implementation."
