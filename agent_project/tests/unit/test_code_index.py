"""Phase 4 code-index + semantic-edit tests."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from agent.code_index.dependency_graph import build_graph, find_dependents, impact_set
from agent.code_index.repo_map import build_repo_map
from agent.code_index.symbol_index import find_definition, find_usages
from agent.core.state import AgentState
from agent.tools.edit import EDIT_FILE_AST, EDIT_FILE_DIFF, EDIT_FILE_STR


def _make_proj(tmp_path: Path) -> Path:
    (tmp_path / "a.py").write_text(
        "def alpha(x, y):\n    return x + y\n\n"
        "class Beta:\n    def gamma(self):\n        return alpha(1, 2)\n"
    )
    (tmp_path / "b.py").write_text(
        "from a import alpha\n\ndef caller():\n    return alpha(3, 4)\n"
    )
    return tmp_path


def test_repo_map_has_functions_and_classes(tmp_path: Path) -> None:
    _make_proj(tmp_path)
    m = build_repo_map(tmp_path)
    assert "def alpha(x, y)" in m
    assert "class Beta" in m
    assert "def gamma(self)" in m


def test_find_definition(tmp_path: Path) -> None:
    _make_proj(tmp_path)
    locs = find_definition(tmp_path, "alpha")
    assert any(loc.kind == "def" for loc in locs)


def test_find_usages(tmp_path: Path) -> None:
    _make_proj(tmp_path)
    locs = find_usages(tmp_path, "alpha")
    files = {loc.file for loc in locs}
    # alpha is called in both a.py (inside Beta.gamma) and b.py
    assert any("b.py" in f for f in files)


def test_dep_graph(tmp_path: Path) -> None:
    _make_proj(tmp_path)
    g = build_graph(tmp_path)
    deps_of_b = g.get("b", set())
    assert "a" in deps_of_b
    assert "b" in find_dependents(g, "a")
    assert "b" in impact_set(g, "a", depth=2)


@pytest.mark.asyncio
async def test_edit_file_str_unique(tmp_path: Path) -> None:
    (tmp_path / "x.py").write_text("hello world\n")
    state = AgentState(working_dir=str(tmp_path))
    out = await EDIT_FILE_STR.execute(
        {"path": "x.py", "old_str": "hello", "new_str": "hi"}, state
    )
    assert "replaced" in out
    assert (tmp_path / "x.py").read_text() == "hi world\n"


@pytest.mark.asyncio
async def test_edit_file_str_ambiguous(tmp_path: Path) -> None:
    (tmp_path / "x.py").write_text("hi\nhi\n")
    state = AgentState(working_dir=str(tmp_path))
    out = await EDIT_FILE_STR.execute(
        {"path": "x.py", "old_str": "hi", "new_str": "hello"}, state
    )
    assert "ERROR" in out


@pytest.mark.asyncio
async def test_edit_file_ast_rename(tmp_path: Path) -> None:
    (tmp_path / "x.py").write_text(
        "def old_name():\n    return 1\n\nprint(old_name())\n"
    )
    state = AgentState(working_dir=str(tmp_path))
    out = await EDIT_FILE_AST.execute(
        {"path": "x.py", "op": "rename_function", "from": "old_name", "to": "new_name"},
        state,
    )
    assert "renamed" in out
    text = (tmp_path / "x.py").read_text()
    assert "def new_name" in text
    assert "print(new_name())" in text


@pytest.mark.asyncio
async def test_edit_file_diff_requires_git(tmp_path: Path) -> None:
    state = AgentState(working_dir=str(tmp_path))
    out = await EDIT_FILE_DIFF.execute({"patch": "garbage"}, state)
    assert "REFUSED" in out


@pytest.mark.asyncio
async def test_edit_file_diff_applies_in_git_repo(tmp_path: Path) -> None:
    # init git, create file, commit
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    (tmp_path / "x.txt").write_text("alpha\nbeta\ngamma\n")
    subprocess.run(["git", "add", "x.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=tmp_path, check=True)

    patch = (
        "diff --git a/x.txt b/x.txt\n"
        "--- a/x.txt\n"
        "+++ b/x.txt\n"
        "@@ -1,3 +1,3 @@\n"
        " alpha\n"
        "-beta\n"
        "+BETA\n"
        " gamma\n"
    )
    state = AgentState(working_dir=str(tmp_path))
    out = await EDIT_FILE_DIFF.execute({"patch": patch}, state)
    assert "applied" in out
    assert (tmp_path / "x.txt").read_text() == "alpha\nBETA\ngamma\n"


@pytest.mark.asyncio
async def test_edit_file_diff_rejects_bad_patch(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    state = AgentState(working_dir=str(tmp_path))
    out = await EDIT_FILE_DIFF.execute(
        {"patch": "diff --git a/nope b/nope\n--- a/nope\n+++ b/nope\n@@ -1,1 +1,1 @@\n-x\n+y\n"},
        state,
    )
    assert "REJECTED" in out or "FAILED" in out
