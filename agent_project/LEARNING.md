# Agent Harness 学习文档

> 一份手把手讲清楚 **从用户输入到 Agent 完成任务** 整个链路的学习文档。
> 适用对象：第一次接触 LLM Agent / 工具调用 / Coding Agent 工程的开发者。

---

## 目录

1. [整体定位与设计哲学](#1-整体定位与设计哲学)
2. [项目结构总览](#2-项目结构总览)
3. [核心数据结构](#3-核心数据结构)
4. [启动流程：从 `python -m agent.main` 开始](#4-启动流程)
5. [主循环：Agent Loop 的一次完整往返](#5-主循环agent-loop-的一次完整往返)
6. [LLM 客户端层：把消息送给 DeepSeek 并解析流](#6-llm-客户端层)
7. [工具系统：注册、调度、执行、压缩](#7-工具系统)
8. [权限系统：5 级模式 + 细粒度授权](#8-权限系统)
9. [代码理解与语义编辑](#9-代码理解与语义编辑)
10. [Memory + TodoList + 8 段压缩](#10-memory--todolist--8-段压缩)
11. [Verification Loop：自动测试与修复](#11-verification-loop)
12. [Workspace Isolation：host / worktree / docker](#12-workspace-isolation)
13. [并发调度：safe 并发，unsafe 串行](#13-并发调度)
14. [Steering / Interrupt / Checkpoint](#14-steering--interrupt--checkpoint)
15. [Sub-Agent + Hooks](#15-sub-agent--hooks)
16. [CLI / MCP / 可观测性](#16-cli--mcp--可观测性)
17. [完整端到端示例：写一个 test.md](#17-完整端到端示例)
18. [设计权衡与扩展点](#18-设计权衡与扩展点)

---

## 1. 整体定位与设计哲学

这个项目是一个**模仿 Claude Code 的终端 AI Coding Agent Harness**。Harness（"框架/支架"）的含义是：**LLM 本身只负责"思考"，所有"动手"的能力都来自外部工具**。

整个系统要回答的核心问题是：

> **当 LLM 想做某件事（读文件、改代码、跑测试）时，框架如何安全、确定、可观测地把它执行掉，并把结果送回去让 LLM 继续？**

### 1.1 三个约束哲学

| 约束 | 含义 | 体现 |
|---|---|---|
| **不要相信模型** | 模型可能幻觉、可能要求危险操作 | 权限系统、bash 拦截、敏感文件保护 |
| **不要污染主目录** | Agent 写错代码不能毁掉用户工程 | Worktree / Docker 隔离 |
| **闭环反馈** | 改完代码必须验证 | run-verify-retry 循环 |

### 1.2 一图概括

```
┌─────────────────────────────────────────────────────────────┐
│                   用户在终端输入一句话                       │
└──────────────────────────┬──────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│  REPL (cli/repl.py)                                         │
│   - 是斜杠命令？→ handle_slash() 直接返回                    │
│   - 否则 → run_agent_loop()                                  │
└──────────────────────────┬──────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│  Agent Loop (core/loop.py)                  循环直到 done    │
│   1. messages.append({"role":"user", ...})                  │
│   2. client.stream(...)  ──流式──→  text_delta / tool_use   │
│   3. 累积 text_buf 与 tool_calls                             │
│   4. 没工具 → done；有工具 → executor.execute_calls()        │
│   5. tool_results 回填到 messages，回到 2                    │
└──────────────────────────┬──────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│  Tool Executor (tools/executor.py)                          │
│   - 并发分桶：safe 工具 gather，unsafe 串行                  │
│   - PermissionEngine.check()  ←── 用户可能被弹窗询问          │
│   - 执行 tool.execute(input, state)                         │
│   - compress_tool_result()                                  │
│   - JSONL 日志                                               │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. 项目结构总览

```
agent/
├── api/
│   ├── client.py        # DeepSeekClient: OpenAI 兼容流式客户端
│   └── types.py         # PermissionMode/SandboxMode/StreamEvent/LoopEvent
├── core/
│   ├── loop.py          # run_agent_loop —— 主循环
│   ├── state.py         # AgentState —— 会话级状态容器
│   ├── session.py       # 文件路径助手 (sessions/, logs/)
│   └── errors.py        # 5 种自定义异常
├── tools/
│   ├── base.py          # AgentTool dataclass
│   ├── registry.py      # ToolRegistry: name → AgentTool
│   ├── executor.py      # ToolExecutor: 调度 + 权限 + 压缩 + 日志
│   ├── result_compressor.py
│   ├── fs.py            # read_file / write_file / list_dir / glob_files
│   ├── search.py        # search_files (grep)
│   ├── bash.py          # bash + 危险命令拦截
│   ├── web.py           # web_fetch
│   ├── todo.py          # TodoRead / TodoWrite
│   ├── edit.py          # edit_file_diff / _str / _ast
│   ├── code_index_tools.py  # repo_map / find_symbol / find_usages
│   └── agent_tool.py    # agent_task (sub-agent)
├── permissions/
│   ├── modes.py         # PermissionMode 枚举 re-export
│   ├── grants.py        # PermissionGrant + fingerprint
│   ├── rules.py         # 静态决策矩阵
│   └── engine.py        # PermissionEngine
├── code_index/
│   ├── ast_parser.py    # parse_file / format_args
│   ├── repo_map.py      # 全仓库符号摘要
│   ├── symbol_index.py  # find_definition / find_usages
│   └── dependency_graph.py
├── memory/
│   ├── claude_md.py     # 加载 .claude/CLAUDE.md
│   ├── context.py       # build_system_prompt
│   ├── compaction.py    # 8 段压缩
│   └── tool_result_store.py
├── verification/
│   ├── test_runner.py   # 检测/运行 pytest/jest/go
│   ├── failure_analyzer.py  # 提取错误签名
│   ├── retry_policy.py
│   └── integration.py
├── sandbox/
│   ├── workspace.py     # HostWorkspace
│   ├── git_worktree.py
│   ├── docker_executor.py
│   └── filesystem_guard.py
├── runtime/
│   ├── interrupt.py
│   ├── command_queue.py
│   └── checkpoint.py    # 保存/恢复 AgentState
├── hooks/
│   ├── events.py        # 15 个生命周期事件枚举
│   └── engine.py
├── subagent/
│   ├── spawner.py
│   └── coordinator.py
├── cli/
│   ├── repl.py          # 主交互循环
│   ├── commands.py      # 斜杠命令
│   └── renderer.py      # Rich 终端输出
├── mcp/
│   └── client.py        # MCP 配置读取 stub
├── utils/
│   ├── paths.py         # ensure_inside / assert_not_sensitive
│   ├── logger.py        # JSONL appender
│   ├── tokens.py
│   └── config.py        # .env 加载
└── main.py
```

**模块依赖方向**（箭头 = 调用）：

```
cli ──→ core ──→ api / tools / permissions / memory / hooks
              ↘  verification / sandbox / runtime / subagent
tools ──→ utils
permissions ──→ tools.bash (危险命令检测)
```

---

## 3. 核心数据结构

理解这 4 个数据结构，就理解了系统的"血液"。

### 3.1 `AgentState` (core/state.py:48)

会话级**唯一可变容器**，从 REPL 创建之后被传遍所有模块。

```python
@dataclass
class AgentState:
    session_id: str           # uuid，用于日志/checkpoint 文件命名
    messages: list[dict]      # OpenAI/Anthropic 风格的多轮消息
    working_dir: str          # 工作目录
    model: str                # "deepseek-chat"
    permission_mode: PermissionMode
    sandbox_mode: SandboxMode
    abort_event: asyncio.Event  # 中断信号
    is_sub_agent: bool        # 子 agent 不能再 spawn 子 agent
    todo_list: list[TodoItem]
    verification: VerificationState  # 自动修复状态
    granted_permissions: list[PermissionGrant]
    turn_count: int
```

为什么是单一可变状态？因为 Agent 每一轮的"思考"必须能看到之前所有的工具结果、Todo 进展、错误。而把这堆东西作为参数层层传递会非常笨重，所以用一个对象贯穿全局。

### 3.2 `StreamEvent` vs `LoopEvent` (api/types.py)

两种粒度的事件：

| 层级 | 类型 | 含义 |
|---|---|---|
| **底层** | `StreamEvent` | LLM 流的原始 token：`text_delta` / `tool_use_start` / `tool_use_end` / `message_stop` |
| **高层** | `LoopEvent` | 给 UI 看的事件：`text` / `tool_start` / `tool_end` / `error` / `done` / `interrupted` |

中间转换发生在 `loop._handle_event`。**好处**：替换 LLM 提供商时只需要重写 `StreamEvent` 产出方，UI 层不动。

### 3.3 `AgentTool` (tools/base.py)

```python
@dataclass(frozen=True)
class AgentTool:
    name: str
    description: str
    input_schema: dict          # JSON Schema，给 LLM 看
    required_permission: str    # "readonly" / "workspace_write" / "shell" / ...
    is_concurrent_safe: bool    # 是否可与同类工具并发执行
    mutates_workspace: bool
    execute: Callable[[dict, AgentState], Awaitable[str]]  # 真正的实现
```

**关键**：工具是数据，不是类。`execute` 是一个普通的 async 函数。这种设计避免了"为每个工具写一个类"的样板代码。

### 3.4 `messages` 列表的格式

这是 LLM 看到的对话历史，整个项目最重要的"输入"。格式（混合自 OpenAI/Anthropic 风格）：

```python
[
    # 用户原始话
    {"role": "user", "content": "帮我写一个 hello.py"},

    # LLM 回复（含文本 + 工具调用）
    {"role": "assistant", "content": [
        {"type": "text", "text": "好的，我来创建。"},
        {"type": "tool_use", "id": "call_1", "name": "write_file",
         "input": {"path": "hello.py", "content": "print('hi')"}}
    ]},

    # 工具执行结果回填
    {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "call_1",
         "content": "created: hello.py (15 bytes)", "is_error": False}
    ]},

    # LLM 的下一轮回复
    {"role": "assistant", "content": [{"type": "text", "text": "完成了！"}]}
]
```

`DeepSeekClient` 在 `_convert_messages_to_openai` 里把这种格式翻译成 OpenAI 标准的 `{role, content, tool_calls}` 形式。

---

## 4. 启动流程

```
python -m agent.main
       ↓
agent/__main__.py
       ↓ from agent.main import main; main()
agent/main.py: main()
       ↓ asyncio.run(repl())
agent/cli/repl.py: repl()
```

**`repl()` 函数做的事**（cli/repl.py）：

1. **加载 .env** — `load_env()`
2. **初始化 AgentState** — 从环境变量读取 mode/sandbox
3. **注册全部工具** — `register_builtin_tools(registry)`
4. **构建 PermissionEngine** — 注入 `_ask_user_permission` 作为 reviewer
5. **构建 ToolExecutor** — 把 registry / permission / hook 拼起来
6. **创建 DeepSeekClient** — 读取 `DEEPSEEK_API_KEY`
7. **打印 Banner**
8. **注册 SIGINT 处理器** — Ctrl+C → `abort_event.set()`
9. **进入主循环**：
   ```python
   while True:
       user_input = await read_stdin()
       if user_input.startswith("/"):
           handle_slash(...)        # 斜杠命令直接返回
           continue
       state.reset_abort()
       async for ev in run_agent_loop(...):
           render(ev)               # text_delta / tool_start / ...
   ```

**关键 trick**：`run_in_executor(None, lambda: input(...))` —— 因为 `input()` 是阻塞调用，把它放进线程池才不会卡住整个 asyncio 事件循环。

---

## 5. 主循环：Agent Loop 的一次完整往返

这是整个项目最核心的 100 行代码（`core/loop.py:32`）。让我们一步步追踪。

### 5.1 输入

```python
async def run_agent_loop(
    user_message: str,           # 用户这一次的输入
    state: AgentState,           # 会话状态
    client: LLMClient,           # DeepSeek 客户端
    executor: ToolExecutor,      # 工具调度器
    system_prompt: str | None,   # 由 build_system_prompt() 构造
    max_turns: int = 25,         # 单次最多多少轮工具调用
)
```

### 5.2 输出

`AsyncIterator[LoopEvent]` —— 一个异步生成器。调用方 (REPL) 用 `async for ev in ...` 拿事件流。

### 5.3 执行逻辑（伪代码）

```python
state.messages.append({"role": "user", "content": user_message})

for turn in range(max_turns):              # 最多 25 轮工具调用
    if state.abort_event.is_set():
        yield LoopEvent("interrupted")
        return

    # ── 1) 流式调用 LLM ──────────────────────────────────
    text_buf, tool_calls = [], []
    async for ev in client.stream(model, system, messages, tools_schema):
        # ev 可能是 text_delta / tool_use_start / tool_use_end / message_stop
        if ev.type == "text_delta":
            text_buf.append(ev.text)
            yield LoopEvent("text", text=ev.text)   # ← REPL 实时渲染
        elif ev.type == "tool_use_start":
            yield LoopEvent("tool_start", tool_name=ev.tool_name)
        elif ev.type == "tool_use_end":
            tool_calls.append({"id": ev.tool_id, "name": ev.tool_name, ...})

    # ── 2) 把 assistant 的回复存回 messages ─────────────────
    assistant_content = []
    if text_buf:
        assistant_content.append({"type": "text", "text": "".join(text_buf)})
    for tc in tool_calls:
        assistant_content.append({"type": "tool_use", "id": tc["id"], ...})
    state.messages.append({"role": "assistant", "content": assistant_content})

    # ── 3) 没工具调用 → 任务完成，退出 ──────────────────────
    if not tool_calls:
        yield LoopEvent("done", text="".join(text_buf))
        return

    # ── 4) 有工具调用 → 执行 + 回填结果 ──────────────────
    results = await executor.execute_calls(tool_calls, state)
    state.messages.append({"role": "user", "content": results})

    for r in results:
        yield LoopEvent("tool_end", tool_name=r["_tool_name"],
                        tool_result=r["content"][:500])
    # 回到循环开头，让 LLM 看着新的工具结果继续
```

### 5.4 关键点

1. **流式而不是一次性返回** —— 用户能看到 LLM 边想边打字
2. **工具调用累积，不是单个执行** —— 一轮 LLM 输出可能要求 5 个工具，全部累积后**统一交给 executor**，由 executor 决定哪些可以并发
3. **每一轮工具结果都进 messages** —— 让 LLM 下一轮看到自己的"动作结果"
4. **退出条件**：
   - 没工具调用（LLM 觉得任务完成了）
   - `abort_event` 被设置（用户中断）
   - 达到 `max_turns`（防止无限循环）
   - 发生未捕获异常

---

## 6. LLM 客户端层

文件：`agent/api/client.py`

### 6.1 接口契约

任何 LLM 客户端只要实现 `LLMClient` Protocol 就能即插即用：

```python
class LLMClient(Protocol):
    async def stream(
        self, *, model, system, messages, tools, max_tokens
    ) -> AsyncIterator[StreamEvent]: ...
```

测试代码用的就是 `FakeLLM`（见 `tests/unit/test_loop.py`），它根本不发网络请求。

### 6.2 DeepSeekClient 的核心难点：格式转换

DeepSeek 用 **OpenAI 兼容协议**，但我们项目内部用 **Anthropic 风格**的消息（因为更直观，每个 block 有明确的 `type`）。

#### 工具 schema 转换 (`_convert_tools_to_openai`)

| 内部（Anthropic 风格） | OpenAI 风格 |
|---|---|
| `{"name": "read_file", "description": "...", "input_schema": {...}}` | `{"type": "function", "function": {"name": ..., "description": ..., "parameters": {...}}}` |

#### 消息转换 (`_convert_messages_to_openai`)

最复杂的是 **assistant 消息内嵌 tool_use** 和 **user 消息内嵌 tool_result** 的双向映射。

- 内部 `assistant` 消息 `[{"type": "text"}, {"type": "tool_use", "id": "x"}]`
  → OpenAI `{"role": "assistant", "content": "...", "tool_calls": [{"id": "x", "type": "function", ...}]}`

- 内部 `user` 消息 `[{"type": "tool_result", "tool_use_id": "x", "content": "..."}]`
  → OpenAI 多条 `{"role": "tool", "tool_call_id": "x", "content": "..."}`

### 6.3 流解析

OpenAI 流的特点是 `tool_calls` 的 `arguments` 是**分多个 chunk 流式发送**的（每次几个字符），需要按 `index` 累积：

```python
tc_accum: dict[int, dict] = {}     # index → {id, name, args_buf}

async for chunk in response:
    delta = chunk.choices[0].delta
    if delta.content:
        yield StreamEvent("text_delta", text=delta.content)
    if delta.tool_calls:
        for tc in delta.tool_calls:
            idx = tc.index
            if idx not in tc_accum:
                # 第一次看到，发 tool_use_start
                tc_accum[idx] = {"id": tc.id, "name": tc.function.name, "args_buf": ""}
                yield StreamEvent("tool_use_start", ...)
            if tc.function.arguments:
                tc_accum[idx]["args_buf"] += tc.function.arguments

    # finish_reason 出现时，把累积的 args 一次性 json.loads 后发出
    if choice.finish_reason is not None:
        for entry in tc_accum.values():
            parsed = json.loads(entry["args_buf"])
            yield StreamEvent("tool_use_end", tool_input=parsed, ...)
```

**为什么要等 `finish_reason`？** 因为 `arguments` 是逐字符流的，只有完整后才能解析 JSON。

### 6.4 重试

```python
for attempt in range(3):
    try:
        # ... 正常流式逻辑 ...
        return
    except Exception as exc:
        last_exc = exc
        log.warning(...)
raise ConfigError(f"... after 3 attempts: {last_exc}")
```

简单粗暴的指数无回退重试。生产环境应该加 backoff，第一版够用。

---

## 7. 工具系统

### 7.1 注册：从 `register_builtin_tools` 开始

`tools/executor.py:155` 注册了 17 个工具：

| 工具 | required_permission | concurrent_safe | 作用 |
|---|---|---|---|
| `read_file` | readonly | ✓ | 读文件 |
| `write_file` | workspace_write | ✗ | 写文件 |
| `list_dir` | readonly | ✓ | 列目录 |
| `glob_files` | readonly | ✓ | 通配符匹配 |
| `search_files` | readonly | ✓ | grep 风格搜索 |
| `web_fetch` | external_read | ✓ | HTTP GET |
| `bash` | shell | 条件 | 执行 shell |
| `repo_map` | readonly | ✓ | 仓库符号摘要 |
| `find_symbol` | readonly | ✓ | 找定义 |
| `find_usages` | readonly | ✓ | 找引用 |
| `dependency_trace` | readonly | ✓ | 影响分析 |
| `edit_file_diff` | workspace_write | ✗ | 应用 patch |
| `edit_file_str` | workspace_write | ✗ | 字符串替换 |
| `edit_file_ast` | workspace_write | ✗ | AST 重命名 |
| `TodoRead` | readonly | ✓ | 读 todo |
| `TodoWrite` | readonly | ✗ | 写 todo（共享状态） |
| `agent_task` | subagent | ✗ | 派生子 agent |

### 7.2 执行链：`execute_calls` 完整时序

输入 = LLM 一轮内提出的所有工具调用列表：

```python
[
  {"id": "call_1", "name": "read_file", "input": {"path": "a.py"}},
  {"id": "call_2", "name": "read_file", "input": {"path": "b.py"}},
  {"id": "call_3", "name": "write_file", "input": {"path": "c.py", "content": "..."}},
  {"id": "call_4", "name": "read_file", "input": {"path": "d.py"}},
]
```

`execute_calls` 的算法（tools/executor.py:35）：

```
batch = []
for i, call in enumerate(calls):
    if is_concurrent_safe(call):
        batch.append((i, call))     # 攒到批次里
    else:
        await flush_batch()          # 先把之前攒的并发执行掉
        results[i] = await _execute_one(call)   # 当前不安全，串行执行
await flush_batch()                  # 最后把剩下的批次执行
```

对应上面 4 个调用：
1. call_1, call_2 → batch = [(0, call_1), (1, call_2)]
2. call_3 不安全 → flush batch（call_1 / call_2 并发执行），然后串行执行 call_3
3. call_4 安全 → batch = [(3, call_4)]
4. 循环结束 → flush batch（执行 call_4）

最终顺序：`{call_1, call_2 并发}` → `call_3` → `call_4`。

**关键不变量**：`results[i]` 的下标始终对应 `calls[i]` 的下标，所以 `tool_use_id` 不会错位。

### 7.3 单次执行：`_execute_one`

```
1. 找到 AgentTool（registry.get(name)）
2. 权限检查：permission_engine.check(tool, input, state)
   ↑ 可能抛 PermissionDeniedError，转成 error result
3. PreToolUse hook：返回非 None 字符串 → 阻断
4. 计时开始
5. tool.execute(input, state)  ← 真正的工具实现
6. 计时结束
7. compress_tool_result(name, raw)  ← 压缩输出
8. JSONL 日志（.claude/logs/{session}_tools.jsonl）
9. PostToolUse / PostToolUseFail hook
10. 返回 {"type": "tool_result", "tool_use_id": ..., "content": ..., ...}
```

### 7.4 输出压缩：`result_compressor.py`

工具输出经常很长（一个文件可能上万行）。如果直接塞进 messages，几轮就爆 context。所以每个工具有 token 限制：

```python
TOOL_LIMITS = {
    "bash": 8000,
    "read_file": 12000,
    "search_files": 6000,
    "__default__": 5000,
}
```

两种压缩策略：
- **测试输出（pytest 风格）** → 保留 `FAILED`、`Traceback`、最后 30 行 summary
- **普通长文本** → 头 + 尾，中间标 `[...truncated N chars...]`

**关键**：返回字符串里**明确写出原始大小**，让 LLM 知道这是被截断的。

### 7.5 单个工具的写法（以 `read_file` 为例）

```python
async def _read_file(input: dict, state: AgentState) -> str:
    path = input["path"]
    p = ensure_inside(path, state.working_dir)   # 路径安全
    assert_not_sensitive(p)                       # 敏感文件检查
    if not p.exists():
        return f"ERROR: file not found: {p}"
    text = p.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    selected = lines[offset : offset + limit]
    return f"# {p} (lines ...)\n" + "\n".join(selected)
```

**两条铁律**：
1. **永远 `ensure_inside` + `assert_not_sensitive`** —— 即使权限系统已经查过，工具内部也要再查一遍（纵深防御）
2. **错误用字符串返回，不抛异常** —— 这样 LLM 能看到错误信息并自我修复

### 7.6 路径安全

`utils/paths.py` 的 `ensure_inside` 是**全项目最重要的工具函数**：

```python
def ensure_inside(path, base) -> Path:
    base_resolved = Path(base).resolve()
    p = Path(path)
    if not p.is_absolute():
        p = base_resolved / p           # 相对路径解析到 base，不是 cwd
    resolved = p.resolve()              # 真正解析所有 .. 和符号链接
    try:
        resolved.relative_to(base_resolved)   # 不在 base 下就抛 ValueError
    except ValueError:
        raise PathSecurityError(...)
    return resolved
```

**为什么不用 `path.startswith(base)`？** 因为 `/tmp/project_backup` 字符串上 startswith `/tmp/project`，但根本不是同一个目录。`Path.relative_to` 是**目录树语义的**判断。

---

## 8. 权限系统

### 8.1 模式（5 级）

`permissions/rules.py` 的决策矩阵：

| 工具类别 | readonly | workspace | **prompt** | danger | allow |
|---|---|---|---|---|---|
| readonly | allow | allow | allow | allow | allow |
| external_read | allow | allow | **prompt** | allow | allow |
| workspace_write | deny | allow | **prompt** | allow | allow |
| shell | deny | deny | **prompt** | allow | allow |
| subagent | deny | prompt | **prompt** | allow | allow |

**注意**：`allow` 模式下绝对块仍然生效（rm -rf /、读 .env 等永远被拦截）。

### 8.2 细粒度授权：PermissionGrant

如果用户每次都要回答"允许 bash"，体验会很差。但"一次允许就永久放行所有 bash"又太不安全。折衷方案：**按 fingerprint 授权**。

```python
fp = make_fingerprint("bash", {"command": "pytest"})
# = sha256("bash:" + json.dumps({"command": "pytest"})).hexdigest()[:16]

state.granted_permissions.append(
    PermissionGrant("bash", fingerprint=fp, scope=GrantScope.SESSION)
)
```

下次再来 `bash pytest` → 同 fingerprint → 直接放行。
下次来 `bash rm -rf .` → 不同 fingerprint → 仍然要询问。

### 8.3 一次完整决策（permissions/engine.py）

```
1. 绝对块：bash 命令通过 is_command_blocked() → raise
2. 敏感文件块：path 是 .env / *.pem → 除非有显式 SESSION grant，否则 raise
3. 静态规则：根据 mode + required_permission → "allow" / "deny" / "prompt"
4. SESSION grant 覆盖：如果有 fingerprint 匹配，直接放行
5. "allow" → 通过；"deny" → raise
6. "prompt" → 调用 reviewer（CLI 弹出三选一）
   - "once" → 通过本次
   - "session" → 添加 PermissionGrant，未来同 fingerprint 自动放行
   - "deny" → raise PermissionDeniedError
```

### 8.4 reviewer 注入

```python
# repl.py
async def _ask_user_permission(tool, tool_input, state) -> str:
    console.print(f"Permission required: {tool.name} input={tool_input}")
    choice = await loop.run_in_executor(None, lambda: input("  > "))
    return {"1": "once", "2": "session", "3": "deny"}.get(choice, "deny")

permission_engine = PermissionEngine(reviewer=_ask_user_permission)
```

**测试时**默认的 reviewer 是 `_auto_deny_reviewer`，这样测试不会卡在等待用户输入。

---

## 9. 代码理解与语义编辑

LLM 看到大型项目时，最怕的是**盲目 list_dir + read_file**——读了 100 个文件，token 全用光，还没找到要改的地方。

### 9.1 repo_map：先看地图再走路

`code_index/repo_map.py` 用 AST 提取每个 Python 文件的：
- 顶层 function (`def name(args)`)
- 类 (`class Name`) 及其方法
- 大写常量 (`MAX_RETRIES = ...`)

输出长这样：

```
## agent/core/loop.py
  async def run_agent_loop(user_message, state, client, ...)
  async def _handle_event(ev, text_buf, tool_calls)

## agent/tools/executor.py
  class ToolExecutor
    def __init__(self, registry, permission_engine, hook_engine)
    async def execute_calls(self, calls, state)
    ...
```

整个仓库一张图通常 < 60K 字符 (~15K tokens)。LLM 看完就知道"想改测试用例 → 去 tests/，想改主循环 → core/loop.py"。

### 9.2 find_symbol / find_usages

基于 `ast.walk` 遍历每个 Python 文件：

```python
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef) and node.name == target:
        out.append(Location(file=..., line=node.lineno, kind="def"))
    if isinstance(node, ast.Call) and _call_name(node.func) == target:
        out.append(Location(..., kind="usage"))
```

**实现细节**：调用名提取要同时处理 `ast.Name`（直接调用）和 `ast.Attribute`（方法调用）：

```python
def _call_name(fn):
    if isinstance(fn, ast.Name):     return fn.id
    if isinstance(fn, ast.Attribute): return fn.attr
    return None
```

### 9.3 edit_file_diff：最安全的编辑方式

LLM 给一个 unified diff patch，我们用 `git apply --check` **先验证再应用**：

```python
subprocess.run(["git", "apply", "--check", patch_path], cwd=...)
# returncode != 0 → 拒绝，文件不变
subprocess.run(["git", "apply", patch_path], cwd=...)
```

为什么不用 Python 的 `patch` 库？因为 `git apply` 严格、稳定、错误信息清晰。代价：必须是 git 仓库（不是就拒绝）。

### 9.4 edit_file_ast：libcst 重构

只支持一个 op：`rename_function`。用 `libcst.CSTTransformer`：

```python
class _Ren(cst.CSTTransformer):
    def leave_FunctionDef(self, orig, upd):
        if upd.name.value == old:
            return upd.with_changes(name=cst.Name(new))
        return upd
    def leave_Name(self, orig, upd):
        if upd.value == old:
            return upd.with_changes(value=new)
        return upd
```

CST（具体语法树）保留注释和格式，比 AST 更适合代码改写。

### 9.5 edit_file_str：兜底字符串替换

最简单也最危险。强制要求 `old_str` 在文件里**只出现一次**（防止误改）：

```python
count = text.count(old)
if count != 1:
    return f"ERROR: old_str matches {count} times; refusing"
```

---

## 10. Memory + TodoList + 8 段压缩

### 10.1 三层 Memory 加载顺序

`memory/claude_md.py`：

```
1. ~/.claude/MEMORY.md           ← 全局 memory
2. <cwd>/.claude/CLAUDE.md       ← 项目 memory（向上递归查找）
3. <cwd>/MINICODE.md 或 AGENT.md  ← 兼容
```

加载结果拼接到 `system_prompt`，每轮 LLM 调用都带上。

### 10.2 build_system_prompt

每轮调用 LLM 前，`memory/context.py` 重新构造 system prompt：

```
SYSTEM_PROMPT (固定 15 条规则)
    ↓
+ ## Project Memory (从 CLAUDE.md 加载)
    ↓
+ ## Session: working_dir=..., mode=...
    ↓
+ ## TodoList (state.todo_list 当前内容)
```

**关键**：TodoList 每次都重新注入。这样 LLM 永远知道"我现在该干什么"。

### 10.3 TodoList 工具

`TodoWrite` 强制单 in_progress 不变量：

```python
in_progress_count = sum(1 for t in items if t["status"] == "in_progress")
if in_progress_count > 1:
    return f"ERROR: at most one todo may be in_progress (got {in_progress_count})"
```

为什么？因为 LLM 同时认为多件事都"in_progress"会失焦。强制只能有一件。

### 10.4 8 段压缩（compaction）

触发条件 (`should_compact`)：
- `turn_count >= 30`，或
- 估算 token > budget * 80%

压缩算法 (`compact_messages`)：

```
old messages = [user₁, asst, user(tool_result), asst, ..., asstₙ]
                ↓
new messages = [
    user₁,                               # 段3 原始任务保留
    {role:user, content:"[Compacted]
        Recent errors (5):...
        Total turns: 30"},               # 段4+5 摘要 + 错误
    ...last 10 messages verbatim...      # 段7 最近对话
]
```

实际上 LLM 看到的"段1+段2"（system + memory）来自每轮重新构造的 system prompt，"段6 TodoList"来自 state，所以 messages 列表只需要保留段3、段5（错误）、段7（最近）。

---

## 11. Verification Loop

让 Agent 真的能"自动改 bug"——这是 Coding Agent 区别于聊天机器人的关键。

### 11.1 三步骤

```
1. test_runner.run_tests(working_dir)
   ↓ 检测：pyproject.toml/pytest.ini → pytest
            package.json              → jest
            go.mod                    → go test
   ↓ subprocess 执行，120s timeout
   ↓ 返回 TestRunResult(returncode, stdout, stderr)

2. failure_analyzer.analyze(stdout, stderr)
   ↓ 正则提取 Traceback / Error type / file:line / FAILED tests
   ↓ 计算 signature = sha256(error_type + file + line + msg + tests)[:16]
   ↓ 返回 FailureAnalysis（含 signature）

3. retry_policy.decide(state, analysis)
   ↓ attempts += 1
   ↓ 同 signature 连续出现 2 次 → stop
   ↓ attempts >= max_attempts (默认3) → stop
   ↓ 否则返回 retry_prompt 用作下一轮 LLM 输入
```

### 11.2 为什么需要 signature

防无限循环。如果 LLM 每次都犯同一个错（同一个 traceback），说明它**根本不知道怎么修**，再试 10 次也是浪费。直接停止，让人介入。

### 11.3 集成时机

`integration.verify_after_edit(state)` —— 在每次写文件 / 应用 patch 后调用。第一版只是接口暴露；完整版会通过 `PostToolUse` hook 自动触发。

### 11.4 retry prompt 例子

```
Tests failed (attempt 1/3).
Error type: AssertionError
Error message: expected 5, got 3
Location: tests/test_x.py:42
Failed tests: tests/test_x.py::test_add
Suggested action: Assertion failed — re-check the implementation against the test expectation.

Traceback excerpt:
  File "tests/test_x.py", line 42, in test_add
    assert add(2, 2) == 5
AssertionError

Please analyze the failure and apply a targeted fix.
```

这个字符串作为新的 user message 注入 messages，触发下一轮 LLM 思考。

---

## 12. Workspace Isolation

### 12.1 三种模式

| 模式 | 实现 | 安全级别 | 适用场景 |
|---|---|---|---|
| `host` | 直接在 cwd 运行 | 低 | 开发调试 |
| `worktree` | git worktree 在独立分支 | 中 | **推荐默认** |
| `docker` | docker exec 容器 | 高 | 跑不可信代码 |

### 12.2 Worktree 生命周期

```
GitWorktreeWorkspace(source_dir, session_id).setup()
  ↓
git worktree add -b agent/{session_8} .agent_worktree/agent_{session_8} HEAD
  ↓
Agent 在 worktree 里改文件，主分支不动
  ↓
teardown(remove_branch=False)   ← 默认保留分支！
  ↓
git worktree remove --force ...
```

**关键设计**：`remove_branch=False` 是默认值。计划文档明确要求"任务完成后默认保留 worktree 和 branch，让用户确认后再清理"。这避免了"agent 改了一通然后默默删除分支"的灾难。

### 12.3 Docker 命令注入防御

错误写法（**禁止**）：
```python
# 注入风险：command 里有 " 就完蛋
create_subprocess_shell(f'docker exec {cid} bash -c "{command}"')
```

正确写法：
```python
await asyncio.create_subprocess_exec(
    "docker", "exec", cid, "bash", "-lc", command,   # ← 每个参数独立传递
    ...
)
```

`exec` 系列函数不经过 shell，参数原样传给进程。

---

## 13. 并发调度

详见 §7.2。要点：

| 工具 | concurrent_safe | 说明 |
|---|---|---|
| read_file / list_dir / search_files | ✓ | 只读 IO |
| repo_map / find_symbol | ✓ | 只读分析 |
| web_fetch | ✓ | 只读外部 |
| TodoRead | ✓ | 只读状态 |
| write_file / edit_* | ✗ | 写文件 |
| TodoWrite | ✗ | 写共享状态 |
| bash | **conditional** | 看具体命令 |
| agent_task | ✗ | 资源密集 |

bash 的"条件并发安全"由 `command_is_write()` 判断：
- `git status / log / diff`、`ls`、`cat`、`echo` → 安全
- `rm`、`mv`、`cp`、`pip install`、`npm install`、有 `>` `>>` → 不安全

---

## 14. Steering / Interrupt / Checkpoint

### 14.1 中断流程

```
用户按 Ctrl+C 或输入 /interrupt
    ↓
state.abort_event.set()
    ↓
Agent Loop 在下一次 turn 开头检测到 → yield LoopEvent("interrupted") → return
    ↓
REPL 捕获到 "interrupted" → save_checkpoint(state) → 写入 .claude/sessions/{sess}_checkpoint.json
```

### 14.2 Checkpoint 内容

```json
{
  "session_id": "...",
  "messages": [...],
  "todo_list": [...],
  "verification": {"attempts": 2, ...},
  "permission_mode": "prompt",
  "turn_count": 15
}
```

`load_checkpoint(path)` 返回完整的 `AgentState`。`abort_event` 不被持久化（重启后默认未设置）。

### 14.3 命令队列（设计预留）

`runtime/command_queue.py` 提供 `CommandQueue` —— 让 REPL 在 Agent 跑的时候也能接收用户输入，未来可以实现"边跑边追加指令"的体验。

---

## 15. Sub-Agent + Hooks

### 15.1 Sub-Agent 三大不变量

```python
# 1. 不能递归
if state.is_sub_agent:
    return "REFUSED: sub-agents cannot spawn further sub-agents."

# 2. 默认禁用自动验证（父 agent 统一负责）
child_state.verify_on_edit = False

# 3. 工具池受限
restricted = full_registry.create_restricted(
    [t for t in allowed_tools if t != "agent_task"]
)
```

`SubagentCoordinator` 用 `asyncio.Semaphore` 限制最多 3 个子 agent 同时运行。

### 15.2 Hook 引擎

15 个事件枚举（`hooks/events.py`），每个事件可挂多个回调：

```python
hook_engine.on(HookEvent.PRE_TOOL_USE, my_callback)
hook_engine.on("PostToolUse", another_callback)

result = await hook_engine.fire("PreToolUse", tool=..., input=..., state=...)
# result: 第一个非 None 的回调返回值（用于阻断 PreToolUse）
```

**异常处理**：hook 抛异常会被 catch + log，不会打崩主流程。这是为了让"用户写的 hook 脚本"无法 DDoS 整个 agent。

---

## 16. CLI / MCP / 可观测性

### 16.1 斜杠命令

| 命令 | 实现 | 作用 |
|---|---|---|
| `/help` | `commands._help` | 列出所有命令 |
| `/mode <m>` | 改 `state.permission_mode` | 切权限模式 |
| `/sandbox <m>` | 改 `state.sandbox_mode` | 切沙箱模式 |
| `/tools` | 列 registry | 看注册的工具 |
| `/todo` | 渲染 `state.todo_list` | 看 todo |
| `/compact` | `compact_messages(state)` | 手动压缩 |
| `/cost` | 估算 token | 看消耗 |
| `/diff` | `git diff --stat` | 看改了什么 |
| `/interrupt` | `state.abort_event.set()` | 中断 |
| `/exit` | `SystemExit` | 退出 |

### 16.2 MCP Stub

第一版只读 `.claude/mcp.json` 配置：

```json
{"servers": [{"name": "filesystem", "command": "uvx", "args": ["mcp-server-filesystem", "/tmp"]}]}
```

`ExternalToolProvider.list_tools()` 返回空列表（待实现）。**接口预留好**了，未来接 MCP 协议只需要替换实现。

### 16.3 三种日志

| 文件 | 内容 |
|---|---|
| `.claude/sessions/{id}.jsonl` | session 级事件 |
| `.claude/logs/{id}_tools.jsonl` | 每次工具调用一行 JSON |
| `.claude/logs/{id}_audit.jsonl` | 权限决策审计 |
| `.claude/logs/{id}_cost.jsonl` | token / 费用估算 |

每条 tool log 长这样：

```json
{
  "timestamp": "2026-05-19T03:21:11+00:00",
  "session_id": "abc-123",
  "tool_name": "read_file",
  "input_preview": "{'path': 'README.md'}",
  "result_preview": "# Agent Harness\nClaude...",
  "duration_ms": 3.42,
  "ok": true,
  "error": null
}
```

---

## 17. 完整端到端示例

我们来追踪一次真实交互：**"在 agent 目录下新建 test.md，内容是『这是一个测试 md』"**。

### 17.1 用户输入

```
agent> 你能在D:\LLY\ccDemo\agent_project\agent里新建一个test.md文件，并在文件里写：这是一个测试md吗
```

### 17.2 REPL 处理

```python
user_input = "你能在D:\\LLY\\ccDemo\\agent_project\\agent里新建一个test.md..."
# 不是斜杠命令 → 走 agent loop
state.reset_abort()
system = build_system_prompt(state)
# system 现在包含 SYSTEM_PROMPT + Memory + TodoList(空)
async for ev in run_agent_loop(user_input, state, client, executor, system):
    ...
```

### 17.3 第一轮 LLM 调用

**输入给 DeepSeek**：

```python
messages = [
    {"role": "system", "content": "You are a local autonomous AI coding agent..."},
    {"role": "user", "content": "你能在D:\\... test.md 文件..."},
]
tools = [
    {"type": "function", "function": {"name": "read_file", ...}},
    {"type": "function", "function": {"name": "write_file", ...}},
    ...17 个工具
]
```

**DeepSeek 流式返回**：

```
data: {"choices":[{"delta":{"content":"当然可以！"}}]}
data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_abc","function":{"name":"write_file","arguments":""}}]}}]}
data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"{\"path\""}}]}}]}
data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":":\"D:\\\\..."}}]}}]}
...继续累积 arguments...
data: {"choices":[{"finish_reason":"tool_calls"}]}
```

`DeepSeekClient.stream` 把这些转成 `StreamEvent`：

```
StreamEvent(text_delta, text="当然")
StreamEvent(text_delta, text="可以")
StreamEvent(text_delta, text="！")
StreamEvent(tool_use_start, tool_id="call_abc", tool_name="write_file")
... arguments 累积期间无事件 ...
StreamEvent(tool_use_end, tool_id="call_abc", tool_name="write_file",
            tool_input={"path": "D:\\LLY\\...\\test.md", "content": "这是一个测试md"})
StreamEvent(message_stop)
```

### 17.4 Agent Loop 处理

```python
text_buf = ["当然", "可以", "！"]
tool_calls = [{"id": "call_abc", "name": "write_file",
               "input": {"path": "D:\\...\\test.md", "content": "这是一个测试md"}}]

# yield LoopEvent("text", text="当然")  → REPL: 打印"当然"
# yield LoopEvent("text", text="可以")  → REPL: 打印"可以"
# yield LoopEvent("text", text="！")    → REPL: 打印"！"
# yield LoopEvent("tool_start", tool_name="write_file")  → REPL: 打印"▶ write_file"

state.messages.append({
    "role": "assistant",
    "content": [
        {"type": "text", "text": "当然可以！"},
        {"type": "tool_use", "id": "call_abc", "name": "write_file", "input": {...}}
    ]
})

# 有 tool_calls → 调用 executor
results = await executor.execute_calls(tool_calls, state)
```

### 17.5 Executor 执行

```python
# write_file 不是 concurrent_safe → batch 立即 flush（空），串行执行
# _execute_one(call, state):
tool = registry.get("write_file")              # AgentTool
# 权限检查
await permission_engine.check(tool, input, state)
# state.permission_mode = PROMPT
# tool.required_permission = "workspace_write"
# static_decision(PROMPT, "workspace_write") = "prompt"
# 没有匹配的 SESSION grant
# → 调用 reviewer
verdict = await _ask_user_permission(tool, input, state)
```

终端弹出：

```
Permission required: write_file
  input: {'path': 'D:\\LLY\\ccDemo\\agent_project\\agent\\test.md', 'content': '这是一个测试md'}
  [1] Allow once  [2] Allow for session  [3] Deny
  > 1
```

reviewer 返回 `"once"` → 权限通过。

```python
# 执行
raw = await tool.execute({"path": "D:\\...\\test.md", "content": "这是一个测试md"}, state)
# fs._write_file:
#   p = ensure_inside("D:\\...\\test.md", state.working_dir)  → 通过
#   assert_not_sensitive(p)  → 通过（不是 .env 等）
#   p.parent.mkdir(parents=True, exist_ok=True)
#   p.write_text("这是一个测试md", encoding="utf-8")
#   return "created: D:\\...\\test.md (15 bytes)"

# 压缩
compressed = compress_tool_result("write_file", raw)
# 短输出不压缩，原样返回

# JSONL 日志
jsonl_append(".claude/logs/{sess}_tools.jsonl", {
    "tool_name": "write_file",
    "input_preview": "{'path': '...', 'content': '这是一个测试md'}",
    "result_preview": "created: ...",
    "duration_ms": 1.23,
    "ok": True,
})

# 返回
return {
    "type": "tool_result",
    "tool_use_id": "call_abc",
    "content": "created: D:\\...\\test.md (15 bytes)",
    "is_error": False,
    "_tool_name": "write_file",
    "_error": None,
}
```

### 17.6 回填 + 第二轮 LLM 调用

```python
state.messages.append({
    "role": "user",
    "content": [{"type": "tool_result", "tool_use_id": "call_abc",
                 "content": "created: D:\\...\\test.md (15 bytes)", "is_error": False}]
})

# yield LoopEvent("tool_end", tool_name="write_file",
#                 tool_result="created: D:\\...\\test.md (15 bytes)")

# 回到循环开头，再次调用 LLM
```

第二轮 DeepSeek 输入：

```
[user] 你能在...新建...test.md...
[assistant] (text) 当然可以！ + (tool_use) write_file(...)
[tool] (tool_result) created: D:\...\test.md (15 bytes)
```

DeepSeek 看到工具成功了，回复：

```
StreamEvent(text_delta, text="已经")
StreamEvent(text_delta, text="创建")
StreamEvent(text_delta, text="完成。")
StreamEvent(message_stop)
```

没有新的 tool_calls → loop yield `LoopEvent("done")` → 退出。

### 17.7 文件系统状态

```
D:\LLY\ccDemo\agent_project\agent\test.md
   内容: 这是一个测试md
```

### 17.8 持久化产物

```
.claude/logs/{session}_tools.jsonl   ← 一条 write_file 记录
state.granted_permissions             ← 空（用户选了 "once"）
state.messages                        ← 5 条记录（user, assistant, tool, assistant）
```

---

## 18. 设计权衡与扩展点

### 18.1 关键设计决策

| 决策 | 替代方案 | 为什么这么选 |
|---|---|---|
| 工具是 dataclass + async fn，不是类 | 每个工具一个 Tool 子类 | 减少样板，函数式更清爽 |
| 单一 AgentState 全局传递 | 每函数显式参数 | 模型轮次复杂时参数爆炸 |
| 路径用 `Path.relative_to` | `str.startswith` | 防 `/proj_backup` 这种伪前缀攻击 |
| diff 用 `git apply` | Python `patch` 库 | 严格、错误清晰、官方实现 |
| 工具结果回填用 user role | assistant role | 符合 OpenAI/Anthropic 规范 |
| LLM 接口是 Protocol | 抽象类 | 鸭子类型，Fake 测试零成本 |
| tool 输出永远字符串 | 异常 | LLM 看到错误能自我修复 |
| Hook 错误吞掉 | 抛异常 | 用户脚本不能拖垮主进程 |
| Worktree 默认保留 | 自动删除 | 失败时保留现场利于排查 |

### 18.2 已经预留的扩展点

| 扩展点 | 怎么扩 |
|---|---|
| 新增 LLM 提供商 | 实现 `LLMClient` Protocol，不动其他代码 |
| 新增工具 | 写一个 async fn，包成 `AgentTool`，加进 `register_builtin_tools` |
| 新增权限模式 | 加 `PermissionMode` 枚举值 + `RULES` 表项 |
| 新增编辑策略 | 实现一个 `_edit_file_xxx` 函数，包成 AgentTool |
| 新增 Hook 监听 | `hook_engine.on(HookEvent.X, my_fn)` |
| 接入 MCP 服务器 | 实现 `ExternalToolProvider.list_tools` 返回的 AgentTool |
| 替换 token 计算 | 改 `utils/tokens.py:estimate_tokens` |
| 替换沙箱实现 | 实现 `Workspace` 抽象基类 |

### 18.3 还没做的

- 真正的 token 计数（目前用 4 字符/token 估算）
- 完整 MCP 协议（只读了 config）
- IDE 插件
- 多用户/云端
- 真正的长期记忆（向量化检索）
- Auto-PR 集成

### 18.4 学习路径建议

如果你要彻底搞懂这个项目：

1. **先看 `core/loop.py`** —— 100 行，整个框架的"骨架"
2. **再看 `tools/executor.py`** —— 理解工具调度
3. **跑测试**：`pytest tests/unit/test_loop.py -v`，单步看消息怎么流转
4. **改一个工具**：比如给 `read_file` 加上行号显示
5. **看 `permissions/engine.py`** —— 安全语义最值得反复读
6. **看一遍 `cli/repl.py`** —— 用户视角的入口
7. **打开 `.claude/logs/*_tools.jsonl`** —— 真实跑一次任务后看日志

---

## 附：常用命令速查

```bash
# 启动
python -m agent.main

# 测试
pytest tests/ -q
pytest tests/unit/test_loop.py -v
pytest --cov=agent

# 格式 / 风格
ruff check agent tests
ruff check agent tests --fix
black agent tests
mypy --strict agent

# 调试
AGENT_LOG_LEVEL=debug python -m agent.main
AGENT_PERMISSION_MODE=allow python -m agent.main   # 慎用

# REPL 内
/help
/tools
/mode workspace
/diff
/compact
```

---

> 文档版本：v1 · 对应代码：Phase 1–12 完整实现 + DeepSeek 适配
> 阅读完后，建议**改一个小功能**（例如给 `list_dir` 加 `--depth=2` 选项），动手才真懂。
