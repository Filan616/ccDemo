"""Detect and run the project's test framework."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TestRunResult:
    framework: str
    command: str
    returncode: int
    stdout: str
    stderr: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def detect_framework(working_dir: str | Path) -> tuple[str, list[str]]:
    p = Path(working_dir)
    if (p / "pytest.ini").exists() or (p / "pyproject.toml").exists() or list(p.glob("tests/**/test_*.py")):
        return "pytest", ["python", "-m", "pytest", "-q"]
    if (p / "package.json").exists():
        return "jest", ["npx", "jest", "--silent"]
    if (p / "go.mod").exists():
        return "go", ["go", "test", "./..."]
    return "pytest", ["python", "-m", "pytest", "-q"]


async def run_tests(working_dir: str | Path, timeout: float = 120.0) -> TestRunResult:
    framework, cmd = detect_framework(working_dir)
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(working_dir),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return TestRunResult(framework, " ".join(cmd), 124, "", f"timeout after {timeout}s")
    return TestRunResult(
        framework=framework,
        command=" ".join(cmd),
        returncode=proc.returncode or 0,
        stdout=(stdout_b or b"").decode("utf-8", errors="replace"),
        stderr=(stderr_b or b"").decode("utf-8", errors="replace"),
    )
