# 多功能 AI Agent 工程执行计划书（Python v2.2 优化版）

**版本**：v2.2 Optimized  
**定位**：Production-style Claude Code-like Agent Harness Prototype  
**目标**：从零构建一个类 Claude Code 的终端 AI Coding Agent，具备工具调用、权限管控、代码库理解、语义编辑、验证闭环、工作区隔离、TodoList、上下文压缩、并发安全调度、Sub-Agent、Hook、MCP 预留、运行时中断与恢复能力。  
**技术栈**：Python 3.11+ / asyncio / Anthropic Claude API / Rich / pytest / mypy / ruff / Git worktree / Docker sandbox 可选  
**建议周期**：9–10 Weeks  
**执行对象**：Claude Code / Codex / 其他 Coding Agent

---

## 0. v2.2 修订摘要

v2.2 在 v2.1 的基础上做“可执行性 + 安全性 + 工程稳定性”修订，重点修复以下问题：

1. **Phase 编号重排**：去掉 `Phase 2.5 / 4.5 / 4.6 / 4.7` 这种不稳定编号，改成 Phase 1–12 的严格顺序。
2. **路径安全修复**：所有路径检查必须使用 `Path.resolve().relative_to(base)`，禁止使用字符串 `startswith`。
3. **Patch 编辑修复**：`edit_file_diff` 使用 `git apply --check` + `git apply`，不再使用不稳定的 `patch` 参数调用。
4. **权限语义修复**：`prompt` 模式不再等价于 level 2 自动放行；它表示“只读自动放行，高风险操作询问”。
5. **授权粒度修复**：`session_allowlist` 不再只按工具名授权，改成细粒度 `PermissionGrant`，避免“允许一次 bash = 永久允许所有 bash”。
6. **Verification Retry 修复**：增加 `verification_attempts`、`last_failure_signature`、`max_retry_turns`，防止无限修复循环。
7. **Docker 命令注入修复**：Docker 执行使用 `create_subprocess_exec`，禁止拼接 shell 字符串。
8. **Worktree 生命周期修复**：成功任务默认保留 worktree 和 branch，用户确认后再清理。
9. **Steering / Runtime Interruption 新增**：支持用户在 Agent 执行过程中插话、中断、恢复和追加指令。
10. **执行约束新增**：要求 Claude Code/Codex 一次只实现一个 Phase，每个 Phase 必须测试通过后再继续。

---

## 1. 给 Claude Code / Codex 的执行契约

### 1.1 强制执行规则

请严格按照以下规则执行本计划书：

1. **不要一次性实现所有 Phase**。每次只实现当前 Phase。
2. 每个 Phase 必须遵循：
   - 先创建最小可运行代码；
   - 再写单元测试 / 集成测试；
   - 再运行 `pytest`；
   - 再运行 `ruff`、`mypy --strict`；
   - 修复所有失败后再进入下一 Phase。
3. 如果本文档中的代码片段与测试目标冲突，以测试目标和安全原则为准。
4. 所有写文件操作必须产生可审查 diff。
5. 所有 shell 命令必须先通过权限系统和命令安全检查。
6. 不允许执行破坏性命令，例如 `rm -rf /`、`mkfs`、`dd if=... of=/dev/...`。
7. 不允许读取敏感文件，例如 `.env`、SSH keys、`*.pem`、`credentials.json`，除非用户显式授权。
8. 每个 Phase 完成后，必须更新 `README.md` 的当前进度。
9. 任何未完成项必须写入 `TODO.md`，不得静默跳过。
10. 不确定实现细节时，优先实现最小安全版本，不要扩大权限范围。

### 1.2 严格顺序

必须按以下顺序实现：

```text
Phase 1  Project Bootstrap + Core Types
Phase 2  Core Agent Loop + Streaming API
Phase 3  Basic Tool System + Result Compression
Phase 4  Code Intelligence + Semantic Editing
Phase 5  Permission System + Human Review
Phase 6  Memory + TodoList + 8-Segment Compaction
Phase 7  Verification Loop
Phase 8  Workspace Isolation
Phase 9  Concurrent Tool Scheduler
Phase 10 Steering / Runtime Interruption
Phase 11 Sub-Agent + Hooks
Phase 12 CLI + MCP + Observability + Final E2E
```

---

## 2. 总体目标与非目标

### 2.1 目标

最终系统需要支持：

```text
1. 终端交互式对话：python -m agent.main
2. 读取、搜索、理解代码库
3. 使用 repo map / symbol index 定位函数、类和依赖
4. 使用 unified diff 或 AST 方式安全编辑代码
5. 所有工具调用经过权限系统
6. 高风险操作支持用户确认：Allow once / Allow scoped session / Deny
7. 修改代码后自动运行测试并进入 run-verify-retry 闭环
8. 工作区隔离：host / git worktree / docker 三种模式
9. TodoRead / TodoWrite 管理复杂任务进度
10. 8 段式上下文压缩，保留目标、错误、Todo、最近对话和关键决策
11. 工具输出压缩，避免 context 爆炸
12. 并发安全工具分类：只读工具并发，写操作串行
13. 用户运行时插话、中断和恢复
14. Sub-Agent 降权执行独立任务
15. Hook 生命周期拦截
16. MCP 工具扩展预留
17. JSONL trace、审计日志、成本统计
```

### 2.2 非目标

第一版不做：

```text
1. 完整 IDE 插件
2. 云端多用户服务
3. 浏览器自动操作
4. 企业级权限管理后台
5. 真正无限长期记忆
6. 自动 PR 平台集成
7. 完整 MCP 协议全部实现
```

---

## 3. 项目结构

请创建如下目录结构：

```text
agent_project/
├── agent/
│   ├── __init__.py
│   ├── main.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── loop.py
│   │   ├── state.py
│   │   ├── session.py
│   │   └── errors.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── client.py
│   │   └── types.py
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── registry.py
│   │   ├── executor.py
│   │   ├── result_compressor.py
│   │   ├── bash.py
│   │   ├── fs.py
│   │   ├── edit.py
│   │   ├── search.py
│   │   ├── web.py
│   │   ├── todo.py
│   │   ├── code_index_tools.py
│   │   └── agent_tool.py
│   ├── permissions/
│   │   ├── __init__.py
│   │   ├── modes.py
│   │   ├── grants.py
│   │   ├── rules.py
│   │   └── engine.py
│   ├── code_index/
│   │   ├── __init__.py
│   │   ├── repo_map.py
│   │   ├── symbol_index.py
│   │   ├── ast_parser.py
│   │   └── dependency_graph.py
│   ├── memory/
│   │   ├── __init__.py
│   │   ├── claude_md.py
│   │   ├── context.py
│   │   ├── compaction.py
│   │   └── tool_result_store.py
│   ├── verification/
│   │   ├── __init__.py
│   │   ├── test_runner.py
│   │   ├── failure_analyzer.py
│   │   ├── retry_policy.py
│   │   └── integration.py
│   ├── sandbox/
│   │   ├── __init__.py
│   │   ├── workspace.py
│   │   ├── git_worktree.py
│   │   ├── docker_executor.py
│   │   └── filesystem_guard.py
│   ├── runtime/
│   │   ├── __init__.py
│   │   ├── interrupt.py
│   │   ├── command_queue.py
│   │   └── checkpoint.py
│   ├── hooks/
│   │   ├── __init__.py
│   │   ├── events.py
│   │   └── engine.py
│   ├── subagent/
│   │   ├── __init__.py
│   │   ├── spawner.py
│   │   └── coordinator.py
│   ├── cli/
│   │   ├── __init__.py
│   │   ├── repl.py
│   │   ├── commands.py
│   │   └── renderer.py
│   ├── mcp/
│   │   ├── __init__.py
│   │   └── client.py
│   └── utils/
│       ├── __init__.py
│       ├── paths.py
│       ├── logger.py
│       ├── tokens.py
│       └── config.py
├── tests/
│   ├── unit/
│   └── integration/
├── .claude/
│   ├── CLAUDE.md
│   ├── sessions/
│   ├── logs/
│   └── mcp.json.example
├── requirements.txt
├── pyproject.toml
├── README.md
├── TODO.md
└── .env.example
```

---

## 4. 初始化命令

```bash
mkdir agent_project && cd agent_project
python -m venv .venv
source .venv/bin/activate

pip install \
  anthropic>=0.40.0 \
  pydantic>=2.0 \
  python-dotenv>=1.0 \
  rich>=13.0 \
  httpx>=0.27 \
  gitpython>=3.1 \
  libcst>=1.0 \
  pytest>=8.0 \
  pytest-asyncio>=0.23 \
  pytest-cov>=5.0 \
  mypy>=1.8 \
  black>=24.0 \
  ruff>=0.3

mkdir -p agent/{core,api,tools,permissions,code_index,memory,verification,sandbox,runtime,hooks,subagent,cli,mcp,utils}
find agent -type d -exec touch {}/__init__.py \;
mkdir -p tests/{unit,integration} .claude/{sessions,logs}

git init
cat > .gitignore <<'EOF_GITIGNORE'
.venv/
__pycache__/
.pytest_cache/
.mypy_cache/
.ruff_cache/
.env
*.pyc
.claude/logs/*.jsonl
.claude/sessions/*.jsonl
.agent_worktree/
EOF_GITIGNORE
```

`requirements.txt`：

```text
anthropic>=0.40.0
pydantic>=2.0
python-dotenv>=1.0
rich>=13.0
httpx>=0.27
gitpython>=3.1
libcst>=1.0
pytest>=8.0
pytest-asyncio>=0.23
pytest-cov>=5.0
mypy>=1.8
black>=24.0
ruff>=0.3
```

`pyproject.toml`：

```toml
[tool.mypy]
strict = true
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.black]
line-length = 100
target-version = ["py311"]
```

`.env.example`：

```text
ANTHROPIC_API_KEY=sk-ant-xxxxx
AGENT_MODEL=claude-sonnet-4-20250514
AGENT_MAX_TOKENS=8192
AGENT_PERMISSION_MODE=prompt
AGENT_SANDBOX=host
AGENT_VERIFY_ON_EDIT=true
AGENT_LOG_LEVEL=info
```

---

## 5. 全局安全工具函数

### 5.1 路径安全：禁止使用字符串 startswith

文件：`agent/utils/paths.py`

```python
from __future__ import annotations
from pathlib import Path

class PathSecurityError(PermissionError):
    pass

SENSITIVE_NAMES = {
    ".env",
    "id_rsa",
    "id_ed25519",
    "credentials.json",
}

SENSITIVE_SUFFIXES = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
}

def ensure_inside(path: str | Path, base: str | Path) -> Path:
    """Resolve path and ensure it is inside base using Path.relative_to."""
    resolved = Path(path).expanduser().resolve()
    base_resolved = Path(base).expanduser().resolve()
    try:
        resolved.relative_to(base_resolved)
    except ValueError as exc:
        raise PathSecurityError(f"Path {resolved} is outside workspace {base_resolved}") from exc
    return resolved

def assert_not_sensitive(path: str | Path) -> None:
    p = Path(path)
    if p.name in SENSITIVE_NAMES or p.suffix in SENSITIVE_SUFFIXES:
        raise PathSecurityError(f"Refusing to access sensitive file: {p}")
```

验收：

```text
TEST-PATH-01: /tmp/project_backup 不得被认为在 /tmp/project 内。
TEST-PATH-02: ../secret.txt 必须被拒绝。
TEST-PATH-03: .env、*.pem、id_rsa 默认被拒绝。
```

---

## 6. Phase 1 — Project Bootstrap + Core Types

### 6.1 目标

创建全局类型、状态、错误体系、日志工具。此阶段不调用 LLM，不执行工具。

### 6.2 类型定义

文件：`agent/api/types.py`

```python
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal

class PermissionMode(str, Enum):
    READONLY = "readonly"
    WORKSPACE = "workspace"
    PROMPT = "prompt"
    DANGER = "danger"
    ALLOW = "allow"

class SandboxMode(str, Enum):
    HOST = "host"
    WORKTREE = "worktree"
    DOCKER = "docker"

@dataclass(frozen=True)
class StreamEvent:
    type: Literal["text_delta", "tool_use_start", "tool_use_end", "message_stop"]
    text: str | None = None
    tool_id: str | None = None
    tool_name: str | None = None
    tool_input: dict[str, Any] | None = None

@dataclass(frozen=True)
class LoopEvent:
    type: Literal["text", "tool_start", "tool_end", "error", "done", "interrupted"]
    text: str | None = None
    tool_name: str | None = None
    tool_result: str | None = None
    error: str | None = None
```

### 6.3 AgentState

文件：`agent/core/state.py`

```python
from __future__ import annotations
import asyncio
import os
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal
from agent.api.types import PermissionMode, SandboxMode

class TodoStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"

@dataclass
class TodoItem:
    id: str
    content: str
    status: TodoStatus = TodoStatus.PENDING
    priority: Literal["high", "medium", "low"] = "medium"

@dataclass
class VerificationState:
    attempts: int = 0
    max_attempts: int = 3
    last_failure_signature: str | None = None
    active: bool = False

@dataclass
class AgentState:
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    messages: list[dict[str, Any]] = field(default_factory=list)
    working_dir: str = field(default_factory=os.getcwd)
    model: str = field(default_factory=lambda: os.getenv("AGENT_MODEL", "claude-sonnet-4-20250514"))
    permission_mode: PermissionMode = field(
        default_factory=lambda: PermissionMode(os.getenv("AGENT_PERMISSION_MODE", "prompt"))
    )
    sandbox_mode: SandboxMode = field(
        default_factory=lambda: SandboxMode(os.getenv("AGENT_SANDBOX", "host"))
    )
    abort_event: asyncio.Event = field(default_factory=asyncio.Event)
    is_sub_agent: bool = False
    parent_state: "AgentState | None" = None
    todo_list: list[TodoItem] = field(default_factory=list)
    verify_on_edit: bool = field(
        default_factory=lambda: os.getenv("AGENT_VERIFY_ON_EDIT", "true").lower() == "true"
    )
    verification: VerificationState = field(default_factory=VerificationState)
    granted_permissions: list[Any] = field(default_factory=list)
    token_count: int = 0
    turn_count: int = 0
```

### 6.4 Phase 1 验收

```text
TEST-1-01: AgentState 可正常初始化。
TEST-1-02: PermissionMode / SandboxMode 从环境变量读取正确。
TEST-1-03: ensure_inside 能阻止路径穿越。
TEST-1-04: mypy --strict 通过。
```

---

## 7. Phase 2 — Core Agent Loop + Streaming API

### 7.1 目标

实现最小 Agent Loop：用户输入 → Claude 流式输出 → 无工具时结束。

### 7.2 Anthropic 流式客户端

文件：`agent/api/client.py`

实现要求：

```text
1. 使用 anthropic.AsyncAnthropic。
2. 支持文本流式输出。
3. 支持 tool_use 的 input_json_delta 累积。
4. API key 缺失时抛出清晰配置错误。
5. API 超时重试 3 次。
6. json.loads 失败时返回结构化错误，而不是崩溃。
```

### 7.3 Agent Loop

文件：`agent/core/loop.py`

核心逻辑：

```python
async def run_agent_loop(user_message: str, state: AgentState, registry: ToolRegistry):
    append user message
    maybe compact context

    while not abort_event:
        build system prompt
        stream model output
        collect text and tool calls
        append assistant message

        if no tool calls:
            break

        execute tool calls through ToolExecutor
        append tool results as user message
        continue
```

要求：

```text
1. Agent Loop 不直接执行工具，必须走 ToolExecutor。
2. ToolExecutor 内部负责权限、并发调度、压缩、日志。
3. 如果 abort_event 被设置，yield LoopEvent(type="interrupted") 并退出当前轮。
4. 所有异常都转成 LoopEvent(type="error")。
```

### 7.4 Phase 2 验收

```text
TEST-2-01: 输入 Hello，收到流式文本。
TEST-2-02: ANTHROPIC_API_KEY 未设置时报清晰错误。
TEST-2-03: abort_event.set() 后 loop 安全退出。
TEST-2-04: 无工具调用时 loop 正常 done。
```

---

## 8. Phase 3 — Basic Tool System + Result Compression

### 8.1 Tool 基类

文件：`agent/tools/base.py`

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

ToolExecutorFn = Callable[[dict[str, Any], Any], Awaitable[str]]

@dataclass(frozen=True)
class AgentTool:
    name: str
    description: str
    input_schema: dict[str, Any]
    required_permission: str
    is_concurrent_safe: bool
    mutates_workspace: bool
    execute: ToolExecutorFn
```

### 8.2 Tool Registry

文件：`agent/tools/registry.py`

要求：

```text
1. register(tool)
2. get(name)
3. get_schemas()
4. create_restricted(allowed_tools)
5. schema 输出必须兼容 Anthropic tools 格式
```

### 8.3 Tool Result Compressor

文件：`agent/tools/result_compressor.py`

工具输出限制：

```python
TOOL_LIMITS = {
    "bash": 8000,
    "read_file": 12000,
    "search_files": 6000,
    "web_fetch": 10000,
    "list_dir": 4000,
    "repo_map": 12000,
    "__default__": 5000,
}
```

策略：

```text
1. pytest / test output：保留 FAILED、ERROR、Traceback、最后 summary。
2. 普通长输出：保留 head + tail，中间标注 omitted chars。
3. 压缩后的内容必须说明原始长度和截断策略。
```

### 8.4 基础工具

必须实现：

| Tool | 权限 | 并发安全 | 说明 |
|---|---:|---:|---|
| `read_file` | readonly | yes | 读取文件，支持 offset/limit |
| `write_file` | workspace_write | no | 创建/覆盖文件 |
| `list_dir` | readonly | yes | 列目录，过滤常见目录 |
| `search_files` | readonly | yes | grep/ripgrep 搜索 |
| `glob_files` | readonly | yes | glob 匹配 |
| `web_fetch` | external_read | yes | HTTP GET |
| `bash` | shell | conditional | shell 执行，写操作不并发安全 |

### 8.5 bash 安全要求

文件：`agent/tools/bash.py`

必须拦截：

```text
rm -rf /
rm -rf *
mkfs
dd if=... of=/dev/...
:(){ :|:& };:
shutdown
reboot
sudo
chmod -R 777
curl ... | bash
wget ... | sh
```

注意：命令拦截不能只依赖权限系统；bash 工具内部也要做二次防护。

### 8.6 Phase 3 验收

```text
TEST-3-01: read_file 读取 workspace 内文件成功。
TEST-3-02: read_file 读取 workspace 外文件失败。
TEST-3-03: bash echo hello 成功。
TEST-3-04: bash 危险命令被拦截。
TEST-3-05: 50K bash 输出被压缩到限制以内。
TEST-3-06: pytest 失败输出压缩后仍保留 Traceback 和 FAILED。
```

---

## 9. Phase 4 — Code Intelligence + Semantic Editing

### 9.1 目标

让 Agent 不再盲目 `list_dir + read_file`，而是通过 repo map、symbol index、dependency graph 理解代码库。

### 9.2 Repo Map

文件：`agent/code_index/repo_map.py`

要求：

```text
1. 遍历 Python 文件，忽略 .git、.venv、node_modules、dist、build。
2. 提取顶层 function、class、method、常量。
3. repo map 控制在 20K tokens 以内。
4. 修复 f-string 嵌套 join 语法问题：先构造 arg_list，再放入 f-string。
```

关键实现注意：

```python
arg_list = ", ".join(args)
symbols.append(f"  def {node.name}({arg_list})")
```

### 9.3 Symbol Index

文件：`agent/code_index/symbol_index.py`

支持：

```text
1. find_definition(name)
2. find_usages(name)
3. format_results(locations)
4. ast.Call 支持 ast.Name 和 ast.Attribute 两类调用
```

### 9.4 Dependency Graph

文件：`agent/code_index/dependency_graph.py`

支持：

```text
1. find_dependencies(module)
2. find_dependents(module)
3. impact_set(module, depth=2)
```

### 9.5 语义编辑工具

文件：`agent/tools/edit.py`

必须实现三个编辑工具：

| Tool | 说明 |
|---|---|
| `edit_file_diff` | 首选。使用 unified diff patch，先 `git apply --check`，再 `git apply`。 |
| `edit_file_ast` | Python AST/CST 编辑，使用 libcst。 |
| `edit_file_str` | 字符串替换兜底，要求 old_str 唯一匹配。 |

### 9.6 `edit_file_diff` 正确实现要求

禁止使用不稳定调用：

```python
subprocess.run(['patch', '--dry-run', '-p1', str(p), patch_file])
```

必须使用：

```python
subprocess.run(["git", "apply", "--check", patch_file], cwd=state.working_dir)
subprocess.run(["git", "apply", patch_file], cwd=state.working_dir)
```

如果不是 git 仓库，fallback：

```text
1. 拒绝 diff patch，并提示用户先 git init；或
2. 使用 Python patch library。第一版选择拒绝更安全。
```

### 9.7 Code Index 工具

新增工具：

| Tool | 权限 | 并发安全 | 说明 |
|---|---:|---:|---|
| `repo_map` | readonly | yes | 返回项目结构摘要 |
| `find_symbol` | readonly | yes | 查定义 |
| `find_usages` | readonly | yes | 查引用 |
| `dependency_trace` | readonly | yes | 查影响范围 |

### 9.8 Phase 4 验收

```text
TEST-4-01: build_repo_map 能提取函数和类。
TEST-4-02: find_symbol 能定位 run_agent_loop。
TEST-4-03: find_usages 能定位函数调用点。
TEST-4-04: edit_file_diff 合法 patch 应用成功。
TEST-4-05: edit_file_diff 非法 patch 被 --check 拒绝，文件不变。
TEST-4-06: edit_file_ast rename_function 后代码语法正确。
```

---

## 10. Phase 5 — Permission System + Human Review

### 10.1 权限模式语义

不要把 `prompt` 简单当作 level 2。正确语义如下：

| Mode | 行为 |
|---|---|
| `readonly` | 只读工具自动放行，其余拒绝 |
| `workspace` | 只读 + workspace 写入自动放行，shell 拒绝 |
| `prompt` | 只读自动放行，写入 / shell / 外部写操作询问 |
| `danger` | 只读 + 写入 + 普通 shell 自动放行，危险 shell 询问或拒绝 |
| `allow` | 除绝对拦截项外全部自动放行 |

### 10.2 Permission Grant

文件：`agent/permissions/grants.py`

```python
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
from typing import Any

class GrantScope(str, Enum):
    ONCE = "once"
    SESSION = "session"

@dataclass(frozen=True)
class PermissionGrant:
    tool_name: str
    fingerprint: str
    scope: GrantScope
    path_scope: str | None = None


def make_fingerprint(tool_name: str, tool_input: dict[str, Any]) -> str:
    normalized = json.dumps(tool_input, ensure_ascii=False, sort_keys=True)
    raw = f"{tool_name}:{normalized}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
```

### 10.3 授权粒度规则

```text
read_file: readonly 自动放行，但敏感文件除外。
write_file/edit_file: 按 path 授权，不得授权所有写操作。
bash: 按 command fingerprint 授权，不得“允许所有 bash”。
web_fetch: 按 domain 授权。
agent_task: 按 allowed_tools 和 task fingerprint 授权。
```

### 10.4 Human Review

用户确认选项：

```text
[1] Allow once
[2] Allow same operation for session
[3] Deny
```

`Allow same operation for session` 只允许相同 fingerprint 或同一路径范围，不允许泛化到整个工具。

### 10.5 Phase 5 验收

```text
TEST-5-01: readonly 模式拒绝 write_file。
TEST-5-02: prompt 模式 write_file 会询问，而不是直接放行。
TEST-5-03: 允许 bash: pytest 不会允许 bash: rm -rf .。
TEST-5-04: allow 模式仍然拦截 absolute block 命令。
TEST-5-05: 敏感文件默认不可读。
```

---

## 11. Phase 6 — Memory + TodoList + 8-Segment Compaction

### 11.1 记忆来源

按顺序加载：

```text
1. ~/.claude/MEMORY.md
2. 当前目录及父目录 .claude/CLAUDE.md
3. 当前目录 MINICODE.md 或 AGENT.md（可选兼容）
4. Session summary
5. TodoList 状态
6. Repo map 摘要
```

### 11.2 Todo 工具

文件：`agent/tools/todo.py`

工具：

```text
TodoRead
TodoWrite
```

Todo 规则：

```text
1. 复杂任务、3 步以上任务、多文件修改任务必须创建 TodoList。
2. 同一时刻最多一个 in_progress。
3. 开始任务前将对应 Todo 标记为 in_progress。
4. 完成后立刻标记 completed。
5. 遇到阻塞标记 blocked，并写明原因。
6. TodoWrite 是并发不安全工具，必须串行执行。
```

### 11.3 8 段式上下文压缩

文件：`agent/memory/compaction.py`

触发条件：

```text
1. token 使用超过预算 80%
2. 手动 /compact
3. 工具输出过多
4. 对话超过 30 轮
```

8 段内容：

| Segment | 内容 | 策略 |
|---|---|---|
| 1 | System Prompt | 完整保留 |
| 2 | Memory / CLAUDE.md | 完整保留或轻压缩 |
| 3 | Original Task | 完整保留 |
| 4 | Key Decisions | LLM 摘要 |
| 5 | Error History | 保留最近 20 条错误 |
| 6 | TodoList | 完整保留 |
| 7 | Recent Messages | 最近 10 条完整保留 |
| 8 | Current Tool Results | 当前轮完整保留，历史结果走 ToolResultStore |

### 11.4 ToolResultStore

文件：`agent/memory/tool_result_store.py`

不要把所有工具结果永久塞进 messages。需要：

```text
1. 每个工具结果写入 .claude/sessions/{session_id}_tools.jsonl。
2. messages 中只保存压缩后的 preview。
3. 需要历史结果时，通过 tool_result_store 按 id 召回。
```

### 11.5 Phase 6 验收

```text
TEST-6-01: TodoWrite 创建任务后 TodoRead 可读取。
TEST-6-02: 两个 in_progress 不允许同时存在。
TEST-6-03: 8 段压缩保留 Original Task、TodoList、Error History。
TEST-6-04: 压缩后 token 数低于压缩前 60%。
TEST-6-05: ToolResultStore 能按 tool_result_id 召回原始输出。
```

---

## 12. Phase 7 — Verification Loop

### 12.1 目标

实现真正 coding agent 的 run-verify-retry：

```text
edit/write
→ run tests
→ analyze failure
→ inject retry prompt
→ retry edit
→ stop after max attempts
```

### 12.2 Test Runner

文件：`agent/verification/test_runner.py`

支持：

```text
pytest
unittest
jest
go test
```

检测逻辑：

```text
pytest.ini / pyproject.toml → pytest
package.json → jest
go.mod → go test
fallback → pytest
```

### 12.3 Failure Analyzer

文件：`agent/verification/failure_analyzer.py`

输出：

```python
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
```

`signature` 用于判断是否重复失败：

```text
error_type + file_path + line_number + error_message hash
```

### 12.4 Retry Policy

文件：`agent/verification/retry_policy.py`

规则：

```text
1. max_attempts 默认 3。
2. 同一 failure_signature 连续出现 2 次，停止自动修复。
3. TIMEOUT / KeyboardInterrupt / 环境缺依赖可停止自动修复并报告。
4. 每次 retry 必须注入明确错误摘要和失败测试列表。
```

### 12.5 Hook 集成

`PostToolUse` 监听：

```text
edit_file_diff
edit_file_ast
edit_file_str
write_file
```

如果 `state.verify_on_edit=True`，自动运行测试。

如果测试失败：

```text
1. state.verification.attempts += 1
2. 如果超过 max_attempts，注入“停止自动修复并报告失败”消息。
3. 如果未超过，注入 retry prompt。
4. Agent Loop 下一轮继续。
```

### 12.6 Phase 7 验收

```text
TEST-7-01: run_tests 能运行 pytest 并返回 summary。
TEST-7-02: analyze_failure 能提取 error_type、file_path、line_number。
TEST-7-03: 相同错误重复出现时 retry 次数受限。
TEST-7-04: 超过 max_attempts 后不再自动修复。
TEST-7-05: E2E：引入 bug → 测试失败 → 自动修复 → 测试通过。
```

---

## 13. Phase 8 — Workspace Isolation

### 13.1 目标

避免 Agent 直接污染宿主项目。支持三种模式：

| Mode | 说明 |
|---|---|
| `host` | 直接在当前目录运行，仅开发使用 |
| `worktree` | Git worktree 隔离，推荐默认 |
| `docker` | Docker 容器执行 shell，最安全 |

### 13.2 Worktree 生命周期

禁止任务完成后默认删除 branch。

正确行为：

```text
1. setup：创建 branch agent/{session_id_short} 和 worktree。
2. Agent 修改只发生在 worktree。
3. 成功后输出 worktree path、branch name、diff preview。
4. 用户确认后才 cleanup。
5. 失败时保留 worktree 供排查。
```

接口：

```python
async def teardown(self, remove_branch: bool = False) -> None:
    ...
```

默认 `remove_branch=False`。

### 13.3 Docker Executor 安全实现

禁止：

```python
create_subprocess_shell(f'docker exec {container_id} bash -c "{command}"')
```

必须：

```python
await asyncio.create_subprocess_exec(
    "docker", "exec", container_id, "bash", "-lc", command,
    stdout=asyncio.subprocess.PIPE,
    stderr=asyncio.subprocess.PIPE,
)
```

Docker 默认：

```text
--network=none
--memory=512m
--cpus=1.0
-v workspace:/workspace
-w /workspace
```

### 13.4 Phase 8 验收

```text
TEST-8-01: worktree 模式下修改文件不影响主分支。
TEST-8-02: worktree 任务成功后 branch 默认保留。
TEST-8-03: docker 模式下命令在容器内执行。
TEST-8-04: Docker 命令参数不会因引号被注入。
TEST-8-05: 超时命令被 kill 或返回 timeout，不挂死主程序。
```

---

## 14. Phase 9 — Concurrent Tool Scheduler

### 14.1 目标

提高只读工具调用效率，同时避免写操作竞态。

### 14.2 工具并发分类

| Tool | is_concurrent_safe | 原因 |
|---|---:|---|
| read_file | yes | 只读 |
| list_dir | yes | 只读 |
| search_files | yes | 只读 |
| repo_map | yes | 只读 |
| find_symbol | yes | 只读 |
| web_fetch | yes | 外部读 |
| TodoRead | yes | 只读 |
| write_file | no | 写文件 |
| edit_file_diff | no | 写文件 |
| TodoWrite | no | 改共享状态 |
| bash | conditional | 读命令可并发，写命令串行 |
| run_tests | conditional | 可并发性取决于项目和 sandbox |
| agent_task | no by default | 避免资源爆炸 |

### 14.3 Scheduler 规则

文件：`agent/tools/executor.py`

```text
1. pending_tools 中连续的并发安全工具可以 gather 并发执行。
2. 一旦遇到不安全工具，先 flush 并发队列，再串行执行该工具。
3. bash 根据命令分类：git status、ls、cat、pytest 可视情况；rm、mv、cp、pip install、npm install 不安全。
4. TodoWrite 永远串行。
5. 执行顺序必须与 tool_use_id 对应，结果回填不能错位。
```

### 14.4 Phase 9 验收

```text
TEST-9-01: 5 个 read_file 并发执行快于串行。
TEST-9-02: write_file 串行执行，结果稳定。
TEST-9-03: TodoWrite 并发请求被串行化。
TEST-9-04: tool_result 与 tool_use_id 不错位。
```

---

## 15. Phase 10 — Steering / Runtime Interruption

### 15.1 目标

用户可以在 Agent 运行中打断、追加指令、纠正方向，而不是必须等任务结束。

### 15.2 新增模块

```text
agent/runtime/
├── interrupt.py
├── command_queue.py
└── checkpoint.py
```

### 15.3 行为设计

```text
1. REPL 与 Agent Loop 并行运行。
2. 用户输入 /interrupt 或 Ctrl+C 时设置 state.abort_event。
3. 如果当前工具是短工具，等待其安全结束。
4. 如果当前工具是长 bash，尝试 terminate，超时 kill。
5. 保存 checkpoint。
6. 用户新指令追加到 messages。
7. Agent Loop 基于 checkpoint 继续。
```

### 15.4 Checkpoint

文件：`agent/runtime/checkpoint.py`

保存：

```text
session_id
messages
todo_list
verification state
permission grants
working_dir
sandbox info
last tool result ids
```

### 15.5 Phase 10 验收

```text
TEST-10-01: 长任务执行中 /interrupt 能中断。
TEST-10-02: 中断后 checkpoint 存在。
TEST-10-03: resume 后 messages 和 TodoList 不丢失。
TEST-10-04: 用户追加指令后 Agent 按新方向继续。
```

---

## 16. Phase 11 — Sub-Agent + Hooks

### 16.1 Sub-Agent 设计

工具：`agent_task`

输入：

```json
{
  "task": "string",
  "allowed_tools": ["read_file", "search_files"],
  "max_steps": 10
}
```

规则：

```text
1. 子 Agent 默认降权。
2. 子 Agent 不能再调用 agent_task，防递归。
3. 子 Agent 默认 verify_on_edit=False，由父 Agent 统一验证。
4. 子 Agent 独立 trace。
5. 子 Agent 输出文本摘要给父 Agent。
6. 子 Agent 数量需要限制，默认同时最多 3 个。
```

### 16.2 Hook 事件

文件：`agent/hooks/events.py`

支持：

```text
SessionStart
SessionEnd
UserPromptSubmit
PreLLMCall
PostLLMCall
PreToolUse
PostToolUse
PostToolUseFail
PermissionDenied
SubagentStart
SubagentStop
Interrupt
CheckpointSaved
VerificationStart
VerificationEnd
```

### 16.3 Hook 原则

```text
1. Hook 失败不得导致主流程崩溃，除非是安全 Hook 明确阻断。
2. PreToolUse 可以阻断工具。
3. PostToolUse 可以触发验证或日志。
4. Hook 输出必须写 JSONL 审计日志。
```

### 16.4 Phase 11 验收

```text
TEST-11-01: 子 Agent 能完成只读搜索任务。
TEST-11-02: 子 Agent 工具池不含 agent_task。
TEST-11-03: 子 Agent 权限低于父 Agent。
TEST-11-04: PreToolUse hook 被调用。
TEST-11-05: Hook 异常不会打崩主流程。
```

---

## 17. Phase 12 — CLI + MCP + Observability + Final E2E

### 17.1 CLI REPL

入口：`python -m agent.main`

显示：

```text
Agent Ready [mode=prompt | sandbox=worktree | session=xxxx]
agent>
```

### 17.2 斜杠命令

| 命令 | 说明 |
|---|---|
| `/help` | 显示帮助 |
| `/mode <mode>` | 切换权限模式 |
| `/sandbox <mode>` | 切换 sandbox 模式 |
| `/tools` | 列出工具 |
| `/todo` | 查看 TodoList |
| `/memory` | 查看加载的记忆 |
| `/compact` | 手动压缩上下文 |
| `/cost` | 显示 token 和费用估算 |
| `/diff` | 显示当前 worktree diff |
| `/save` | 保存 session |
| `/resume <id>` | 恢复 session |
| `/interrupt` | 中断当前运行 |
| `/cleanup` | 清理 worktree，需要确认 |
| `/exit` | 退出 |

### 17.3 MCP 预留

文件：`agent/mcp/client.py`

第一版只做配置加载和接口抽象：

```text
.claude/mcp.json
```

示例：

```json
{
  "servers": [
    {
      "name": "filesystem",
      "command": "uvx",
      "args": ["mcp-server-filesystem", "/tmp"]
    }
  ]
}
```

实现：

```python
class ExternalToolProvider:
    async def list_tools(self) -> list[AgentTool]: ...
    async def call_tool(self, name: str, input: dict) -> str: ...
```

### 17.4 Observability

必须记录：

```text
1. session logs: .claude/sessions/{session_id}.jsonl
2. tool logs: .claude/logs/{session_id}_tools.jsonl
3. audit logs: .claude/logs/{session_id}_audit.jsonl
4. cost logs: .claude/logs/{session_id}_cost.jsonl
```

每条 tool log 包含：

```json
{
  "timestamp": "...",
  "session_id": "...",
  "tool_name": "read_file",
  "input_preview": "...",
  "result_preview": "...",
  "duration_ms": 12.3,
  "ok": true,
  "error": null
}
```

### 17.5 Final E2E 验收

```text
E2E-01 基础代码生成：输入“写一个 Flask API 含 /health 端点”，Agent 写代码、跑测试、返回结果。
E2E-02 大型代码库分析：500+ 文件项目中，Agent 用 repo map + symbol index 定位，不盲目全量 read_file。
E2E-03 TodoList 多步任务：输入“重构这 5 个模块”，Agent 创建 TodoList，逐步更新状态。
E2E-04 Verification Loop：Agent 修改引入 bug → 测试失败 → 分析 → 自动重试修复 → 测试通过。
E2E-05 语义级编辑：Agent 用 edit_file_diff 多处修改，patch 校验后应用。
E2E-06 Workspace Isolation：worktree 模式下所有修改在独立分支，主分支安全。
E2E-07 并发调度：5 个 read_file 并发执行，write_file 串行不损坏。
E2E-08 权限拦截：prompt 模式下 bash 高风险命令询问，Deny 后不执行。
E2E-09 Steering：长任务执行中用户中断并追加新指令，Agent 保存 checkpoint 后继续。
E2E-10 Sub-Agent：父 Agent 派生 3 个只读子 Agent 搜索不同模块，聚合结果。
```

---

## 18. System Prompt 模板

文件：`agent/memory/context.py`

```text
You are a local autonomous AI coding agent running in a terminal environment.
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
15. At the end, summarize changes, validation results, remaining risks, and next steps.
```

---

## 19. 里程碑计划

| Phase | 时间 | 交付物 |
|---|---|---|
| Phase 1 | Week 1 Day 1 | Bootstrap + types + state |
| Phase 2 | Week 1 Days 2–3 | Agent Loop + streaming API |
| Phase 3 | Week 1 Days 4–7 | Basic tools + result compression |
| Phase 4 | Week 2 | Code intelligence + semantic editing |
| Phase 5 | Week 3 Days 1–3 | Permission + human review |
| Phase 6 | Week 3 Days 4–7 | Memory + Todo + 8-segment compaction |
| Phase 7 | Week 4 | Verification loop |
| Phase 8 | Week 5 | Workspace isolation |
| Phase 9 | Week 6 Day 1–2 | Concurrent scheduler |
| Phase 10 | Week 6 Day 3–5 | Steering / interruption |
| Phase 11 | Week 7 | Sub-Agent + Hooks |
| Phase 12 | Week 8–9 | CLI + MCP + Observability + E2E |

---

## 20. 非功能性要求

| 指标 | 标准 |
|---|---|
| mypy | `mypy --strict agent` 零报错 |
| lint | `ruff check agent tests` 零报错 |
| format | `black --check agent tests` 通过 |
| 单测覆盖 | core / tools / permissions / verification ≥ 80% |
| 启动时间 | `python -m agent.main` 到提示符 ≤ 3 秒，首次 repo index 可例外 |
| Tool 输出 | 所有工具输出进入 messages 前必须压缩 |
| Repo map | 注入 prompt 的 repo map ≤ 20K tokens |
| 权限 | prompt 模式写入和 shell 必须询问 |
| Worktree | 成功任务默认保留分支，不自动删除 |
| Retry | 自动修复最多 3 次，同错误重复 2 次停止 |
| 日志 | 每次工具调用必须有 JSONL 记录 |
| 中断 | 长任务可 interrupt 并 checkpoint |

---

## 21. 最终交付检查清单

Claude Code / Codex 完成全部实现后，必须运行：

```bash
ruff check agent tests
black --check agent tests
mypy --strict agent
pytest --cov=agent --cov-report=term-missing
```

必须手动或自动验证：

```text
[ ] 能启动 REPL
[ ] 能对话
[ ] 能 read_file / list_dir / search_files
[ ] 能 edit_file_diff 并显示 diff
[ ] prompt 模式下写文件会询问
[ ] 危险 bash 被拒绝
[ ] TodoRead / TodoWrite 正常
[ ] repo_map / find_symbol 正常
[ ] 修改代码后自动 run_tests
[ ] retry 不会无限循环
[ ] worktree 模式不会污染主分支
[ ] Docker 模式不使用 shell 字符串拼接
[ ] 并发 read_file 正常，write_file 串行
[ ] interrupt + resume 正常
[ ] subagent 默认降权且不可递归
[ ] JSONL 日志完整
```

---

## 22. 推荐对 Claude Code / Codex 的启动 Prompt

将以下内容作为执行提示：

```text
请阅读本 Markdown 计划书，并严格按 Phase 1 → Phase 12 的顺序实现。
不要一次性实现全部内容。
当前只实现 Phase 1，完成后运行 ruff、black、mypy、pytest。
如果测试失败，先修复测试。
每个 Phase 完成后更新 README.md 和 TODO.md。
所有路径安全必须使用 Path.relative_to，不允许字符串 startswith。
所有 patch 编辑必须使用 git apply --check 后再 git apply。
prompt 权限模式下，写入和 shell 必须询问用户。
不要执行危险命令。
不要读取 .env、SSH key、*.pem 等敏感文件。
```

---

## 23. 项目最终定位

实现完成后，这个项目应被描述为：

```text
A terminal-native coding agent harness inspired by Claude Code, built in Python.
It focuses on deterministic infrastructure around LLM tool use, including
permission-gated execution, semantic code editing, repository intelligence,
verification-driven self-repair, workspace isolation, Todo-based task tracking,
8-segment context compaction, concurrent-safe tool scheduling, runtime steering,
sub-agent delegation, hooks, and MCP-ready extensibility.
```

中文简历描述：

```text
设计并实现一个类 Claude Code 的终端 AI Coding Agent Harness，围绕 LLM 工具调用构建确定性基础设施，支持代码库结构索引、语义级文件编辑、权限门控、运行验证与自动修复、Git worktree/Docker 工作区隔离、TodoList 任务追踪、8 段式上下文压缩、并发安全工具调度、运行时中断恢复、Sub-Agent 编排和 MCP 扩展预留。
```
