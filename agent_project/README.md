# Agent Harness (Python v2.2)

Claude-Code-like terminal coding agent prototype.

## Status

| Phase | Status |
|---|---|
| Phase 1  Bootstrap + Core Types | done |
| Phase 2  Agent Loop + Streaming | done |
| Phase 3  Tool System + Compression | done |
| Phase 4  Code Intelligence + Editing | done |
| Phase 5  Permission System | done |
| Phase 6  Memory + TodoList + Compaction | done |
| Phase 7  Verification Loop | done |
| Phase 8  Workspace Isolation | done |
| Phase 9  Concurrent Scheduler | done |
| Phase 10 Steering / Interruption | done |
| Phase 11 Sub-Agent + Hooks | done |
| Phase 12 CLI + MCP + Observability | done |

## Quickstart

```bash
python -m venv .venv
source .venv/Scripts/activate  # Windows
pip install -r requirements.txt
cp .env.example .env  # then edit ANTHROPIC_API_KEY
python -m agent.main
```

## Tests

```bash
pytest -q
ruff check agent tests
mypy --strict agent
```
