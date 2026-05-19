"""Three semantic-edit tools: diff (git apply), ast (libcst), str (literal replace)."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from agent.core.state import AgentState
from agent.tools.base import AgentTool
from agent.utils.paths import assert_not_sensitive, ensure_inside


def _is_git_repo(working_dir: str) -> bool:
    if shutil.which("git") is None:
        return False
    r = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=working_dir, capture_output=True, text=True, timeout=10,
    )
    return r.returncode == 0 and r.stdout.strip() == "true"


async def _edit_file_diff(input: dict[str, Any], state: AgentState) -> str:
    patch_text: str = input["patch"]
    if not _is_git_repo(state.working_dir):
        return (
            "REFUSED: edit_file_diff requires a git repository. "
            "Run `git init` in the workspace, or use edit_file_str / edit_file_ast."
        )
    with tempfile.NamedTemporaryFile(
        "w", suffix=".patch", delete=False, encoding="utf-8", newline="\n"
    ) as f:
        f.write(patch_text if patch_text.endswith("\n") else patch_text + "\n")
        patch_path = f.name
    try:
        check = subprocess.run(
            ["git", "apply", "--check", patch_path],
            cwd=state.working_dir, capture_output=True, text=True, timeout=30,
        )
        if check.returncode != 0:
            return (
                "REJECTED by git apply --check:\n"
                + (check.stderr or check.stdout or "(no output)")
            )
        apply = subprocess.run(
            ["git", "apply", patch_path],
            cwd=state.working_dir, capture_output=True, text=True, timeout=30,
        )
        if apply.returncode != 0:
            return "FAILED git apply:\n" + (apply.stderr or apply.stdout)
        return f"applied diff ({len(patch_text)} bytes)"
    finally:
        try:
            Path(patch_path).unlink()
        except OSError:
            pass


async def _edit_file_str(input: dict[str, Any], state: AgentState) -> str:
    path = input["path"]
    old = input["old_str"]
    new = input["new_str"]
    p = ensure_inside(path, state.working_dir)
    assert_not_sensitive(p)
    if not p.exists():
        return f"ERROR: file not found: {p}"
    text = p.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 0:
        return "ERROR: old_str not found"
    if count > 1:
        return f"ERROR: old_str matches {count} times; refusing ambiguous replacement"
    p.write_text(text.replace(old, new, 1), encoding="utf-8")
    return f"replaced 1 occurrence in {p}"


async def _edit_file_ast(input: dict[str, Any], state: AgentState) -> str:
    """Python-only refactor via libcst. Supported op: rename_function.

    input:
      path: str
      op: "rename_function"
      from: str
      to: str
    """
    path = input["path"]
    op = input.get("op", "rename_function")
    p = ensure_inside(path, state.working_dir)
    assert_not_sensitive(p)
    if not p.exists():
        return f"ERROR: file not found: {p}"
    try:
        import libcst as cst
    except ImportError:
        return "ERROR: libcst not installed"
    src = p.read_text(encoding="utf-8")
    tree = cst.parse_module(src)
    if op == "rename_function":
        old = input["from"]
        new = input["to"]

        class _Ren(cst.CSTTransformer):
            def leave_FunctionDef(
                self, original: cst.FunctionDef, updated: cst.FunctionDef
            ) -> cst.FunctionDef:
                if updated.name.value == old:
                    return updated.with_changes(name=cst.Name(new))
                return updated

            def leave_Name(self, original: cst.Name, updated: cst.Name) -> cst.Name:
                if updated.value == old:
                    return updated.with_changes(value=new)
                return updated

        new_tree = tree.visit(_Ren())
        p.write_text(new_tree.code, encoding="utf-8")
        return f"renamed {old} -> {new} in {p}"
    return f"ERROR: unknown op: {op}"


EDIT_FILE_DIFF = AgentTool(
    name="edit_file_diff",
    description="Apply a unified-diff patch via `git apply --check` then `git apply`. Requires a git repo.",
    input_schema={
        "type": "object",
        "properties": {"patch": {"type": "string"}},
        "required": ["patch"],
    },
    required_permission="workspace_write",
    is_concurrent_safe=False,
    mutates_workspace=True,
    execute=_edit_file_diff,
)

EDIT_FILE_STR = AgentTool(
    name="edit_file_str",
    description="Replace a unique old_str with new_str in a single file.",
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "old_str": {"type": "string"},
            "new_str": {"type": "string"},
        },
        "required": ["path", "old_str", "new_str"],
    },
    required_permission="workspace_write",
    is_concurrent_safe=False,
    mutates_workspace=True,
    execute=_edit_file_str,
)

EDIT_FILE_AST = AgentTool(
    name="edit_file_ast",
    description="Python AST/CST edit (libcst). Supported op: rename_function.",
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "op": {"type": "string", "default": "rename_function"},
            "from": {"type": "string"},
            "to": {"type": "string"},
        },
        "required": ["path", "op", "from", "to"],
    },
    required_permission="workspace_write",
    is_concurrent_safe=False,
    mutates_workspace=True,
    execute=_edit_file_ast,
)
