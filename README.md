# ccDemo

一个从零搭建的、模仿 Claude Code 的终端 AI Coding Agent Harness 演示项目。

## 仓库内容

| 路径 | 说明 |
|---|---|
| [Agent_Build_Plan_Python_v2_2_Optimized.md](Agent_Build_Plan_Python_v2_2_Optimized.md) | 项目工程执行计划书（v2.2 优化版）—— 12 个 Phase 的设计、安全规范、验收标准 |
| [agent_project/](agent_project/) | 按计划书完整实现的 Agent Harness 源码 |
| [agent_project/LEARNING.md](agent_project/LEARNING.md) | **学习文档** —— 整体流程、每一步的输入输出、原理与实现细节 |
| [agent_project/README.md](agent_project/README.md) | 子项目自身的快速上手 README |

## 项目定位

围绕 LLM 工具调用构建的**确定性基础设施**，覆盖：

- 终端交互式对话（DeepSeek API，OpenAI 兼容协议）
- 17 个内置工具（read/write/edit/bash/search/repo_map/todo/agent_task...）
- 5 级权限系统 + 细粒度 fingerprint 授权
- 语义级代码编辑（unified diff / libcst AST / 字符串替换）
- 代码库理解（repo_map / find_symbol / dependency_graph）
- Run-verify-retry 自动测试修复闭环
- Git worktree / Docker 三种工作区隔离
- TodoList 任务追踪 + 8 段式上下文压缩
- 并发安全工具调度（safe 工具并发，unsafe 串行）
- 运行时中断 + Checkpoint 恢复
- Sub-Agent 降权派生 + 15 种生命周期 Hook
- MCP 扩展接口预留 + JSONL 全链路日志

完整的工程目标、非目标、安全约束、Phase 划分见 [Agent_Build_Plan_Python_v2_2_Optimized.md](Agent_Build_Plan_Python_v2_2_Optimized.md)。

## 快速开始

```bash
cd agent_project
python -m venv .venv
source .venv/Scripts/activate         # Windows
pip install -r requirements.txt
cp .env.example .env                   # 编辑填入 DEEPSEEK_API_KEY
python -m agent.main
```

进入 REPL 后：

```
agent> /help                # 看所有斜杠命令
agent> /tools               # 看注册的工具
agent> 帮我读一下 README.md  # 普通对话
```

## 实现状态

| Phase | 模块 | 状态 |
|---|---|---|
| 1 | Bootstrap + Core Types | ✅ |
| 2 | Agent Loop + Streaming API | ✅ |
| 3 | Basic Tool System + Compression | ✅ |
| 4 | Code Intelligence + Semantic Editing | ✅ |
| 5 | Permission System + Human Review | ✅ |
| 6 | Memory + TodoList + 8-Segment Compaction | ✅ |
| 7 | Verification Loop | ✅ |
| 8 | Workspace Isolation | ✅ |
| 9 | Concurrent Tool Scheduler | ✅ |
| 10 | Steering / Runtime Interruption | ✅ |
| 11 | Sub-Agent + Hooks | ✅ |
| 12 | CLI + MCP + Observability | ✅ |

**测试覆盖**：76 个单元测试，`pytest` 全部通过，`ruff` 检查零报错。

## 学习路线建议

1. 先读 [Agent_Build_Plan_Python_v2_2_Optimized.md](Agent_Build_Plan_Python_v2_2_Optimized.md) 了解**为什么这么设计**
2. 再读 [agent_project/LEARNING.md](agent_project/LEARNING.md) 了解**怎么实现的**（含完整端到端示例追踪）
3. 跑 `pytest tests/unit/test_loop.py -v` 单步观察消息流转
4. 启动 REPL，开 `AGENT_LOG_LEVEL=debug`，做一次真实任务，看 `.claude/logs/*.jsonl`

## 技术栈

- Python 3.11+ / asyncio
- DeepSeek API（OpenAI 兼容）/ openai SDK
- Rich（终端渲染）
- libcst（AST 重构）
- pytest / ruff / mypy

## License

仅用于学习与原型探索。
