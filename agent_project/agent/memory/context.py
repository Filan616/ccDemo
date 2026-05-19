"""Builds the system prompt + memory header for each turn."""
from __future__ import annotations

from agent.core.state import AgentState, TodoStatus
from agent.memory.claude_md import load_memory

SYSTEM_PROMPT = """You are a local autonomous AI coding agent running in a terminal environment.
You can read files, search code, edit code, run tests, and execute commands through tools.

Core rules:
1. Never hallucinate file contents, command results, or test results.
2. Use repo_map and symbol tools before reading many files.
3. Prefer edit_file_diff for non-trivial edits.
4. Use edit_file_ast only for Python semantic changes.
5. Use edit_file_str only for simple unique replacements.
6. Before changing files, understand the relevant code and tests.
7. After code edits, run tests unless the user explicitly says not to.
8. If tests fail, analyze the failure and retry within the retry limit.
9. Use TodoWrite for complex tasks, multi-file edits, or tasks with 3+ steps.
10. Keep at most one Todo item in_progress.
11. Respect permission decisions. If a tool is denied, explain and continue safely.
12. Do not read sensitive files unless explicitly authorized.
13. Do not run destructive commands.
14. Use subagents only for bounded, independent, mostly read-only tasks.
15. At the end, summarize changes, validation results, remaining risks, and next steps."""


def build_system_prompt(state: AgentState) -> str:
    chunks = [SYSTEM_PROMPT]
    mem = load_memory(state.working_dir)
    if mem:
        chunks.append(f"\n\n## Project Memory\n{mem}")
    chunks.append(f"\n\n## Session\nworking_dir={state.working_dir}\nmode={state.permission_mode.value}")
    if state.todo_list:
        active = [t for t in state.todo_list if t.status == TodoStatus.IN_PROGRESS]
        chunks.append("\n\n## TodoList")
        for t in state.todo_list:
            chunks.append(f"- [{t.status.value}] {t.content}")
        if active:
            chunks.append(f"Currently in_progress: {active[0].content}")
    return "".join(chunks)
