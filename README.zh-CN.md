# oaim · open-ai-memory

跨 Agent 的**长期记忆**，为 AI 编程 Agent 和命令行工作流打造。

`oaim` 让你用的每一个 Agent——Claude Code、Cursor、Codex、普通 shell 会话——共享同一个持久化、可搜索的记忆。一次存储，随处召回。**本地优先、模型无关、零运行时依赖。**

![CI](https://img.shields.io/github/actions/workflow/status/guyuean059-111/open-ai-memory/ci.yml?branch=main&label=CI)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/github/license/guyuean059-111/open-ai-memory)
![PyPI](https://img.shields.io/pypi/v/oaim)

[English](README.md) | **简体中文**

---

## 为什么做这个

AI 编程 Agent 极其强大，却完全没有记忆。每次新会话都从零开始：你的偏好、项目约定、过去的决策——全丢了。而各家工具内置的记忆功能被锁在单一工具里，上下文还存在别人的云上。

`oaim` 是一个**中立记忆层**，架设在所有工具之下：

- **一份记忆，所有 Agent 共享** —— 从 CLI 写入，从 Claude Code、Cursor、Codex 或普通终端召回。
- **本地优先** —— SQLite 或可移植的 JSON 文件，存在你的磁盘上，归你掌控。无账号、无遥测、无锁定。
- **模型无关** —— 支持 OpenAI、Anthropic、DeepSeek、Ollama，甚至完全不接 LLM。
- **零运行时依赖** —— 纯 Python 标准库，装完即用。

## 安装

```bash
pip install oaim
```

就这些。没有配置文件、没有守护进程、没有云账号。

## 快速开始

```bash
# 1. 在当前目录初始化存储
oaim init

# 2. 存储一条持久事实
oaim add "user prefers pnpm over npm" --type preference --tags workflow

# 3. 在任何会话、任何工具中召回
oaim recall "pnpm"
# 1. [preference] user prefers pnpm over npm (0.62 / default)

# 4. 从此不再从空白会话开始
```

## 命令参考

| 命令 | 说明 |
| --- | --- |
| `oaim init` | 初始化存储（cwd 下的 `.oaim/`） |
| `oaim add <text>` | 存储一条记忆（`--type`、`--namespace`、`--tags`、`--source`、`--importance`） |
| `oaim recall <query>` | 排序召回，最佳匹配在前（`-n`、`--namespace`、`--type`） |
| `oaim list` | 列出记忆（`--namespace`、`--type`、`--limit`） |
| `oaim show <id>` | 完整记录，含来源与访问统计 |
| `oaim update <id>` | 修改内容、类型、标签或权重 |
| `oaim delete <id>` | 删除记忆 |
| `oaim search <keyword>` | 纯关键字搜索 |
| `oaim extract` | 用 LLM 从对话中提取记忆（`--file`、`--stdin`、`--dry-run`） |
| `oaim export` | 导出全部（`--format json\|md`、`--out`） |
| `oaim import <file>` | 导入 JSON 导出（自动跳过重复） |
| `oaim stats` | 存储统计 |
| `oaim doctor` | 环境检查（存储、LLM 提供商） |
| `oaim agent-config` | 生成 Claude/Cursor/shell 集成片段 |

## 召回原理

`oaim recall` 不是简单的子串匹配。每个候选按以下维度打分：

- **相关性** —— 词项重叠，带轻量 TF 加权（内置 CJK 友好的 bigram 分词）
- **时效性** —— 指数衰减，半衰期 30 天
- **重要性** —— 你存储时设定的权重
- **访问频率** —— 你反复取用的记忆会自动上浮

评分公式：

```
score = 0.55 * relevance + 0.25 * recency + 0.15 * importance + 0.05 * access
```

## 把对话变成记忆

粘贴一段对话，让 `oaim` 提炼成持久记忆：

```bash
oaim extract --file chat-transcript.md --dry-run   # 先预览
oaim extract --file chat-transcript.md             # 存储提取结果
```

提取器会请求配置的 LLM 返回结构化记忆（事实、偏好、技能、上下文）并以 JSON 输出，且防御式解析——半格式化的回答只会优雅降级，不会让 CLI 崩溃。提供商配置见 [docs/llm.md](docs/llm.md)。

## 存储后端

| 后端 | 默认路径 | 适用场景 |
| --- | --- | --- |
| `sqlite` | `.oaim/memories.db` | 默认；快、事务安全、WAL |
| `json` | `.oaim/memories.json` | 想要可移植、可读、方便 git 管理的文件 |

```bash
oaim --backend json init
oaim --backend json add "this goes into a plain JSON file"
```

## Agent 集成

### Claude Code

```bash
oaim agent-config claude
```

输出一段可直接粘贴到 `CLAUDE.md` 的内容，外加可选 hook——每次会话自动把上下文快照进记忆。

### Cursor

```bash
oaim agent-config cursor
```

输出 `.cursor/rules` 片段，让模型在回答前先召回、在发现新偏好时自动记录。

### Shell

```bash
oaim agent-config shell --out ~/.config/oaim/shell-integration.sh
echo 'source ~/.config/oaim/shell-integration.sh' >> ~/.bashrc
```

提供 `remember`、`whatdidyousay`、`forget` 三个纯 shell 函数——纯终端场景下最小可用的记忆层。

## 与同类对比

| | oaim | ai-memory (Rust) | 内置 Agent 记忆 |
| --- | --- | --- | --- |
| 跨 Agent 使用 | ✅ 任意工具 | ⚠️ 单一厂商 | ❌ 按工具隔离 |
| 存储后端 | SQLite + JSON | 单一 | 厂商专属 |
| 模型提供商 | OpenAI / Anthropic / Ollama / 兼容 | 绑定厂商 | 无 |
| 零运行时依赖 | ✅ 纯标准库 | 需 cargo 工具链 | 无 |
| 纯本地模式 | ✅ 完整 | 部分 | ❌ |

## 架构

```
┌─────────────────────────────────────────────────────────────┐
│  agents: Claude Code · Cursor · Codex · shell · scripts     │
└───────────────┬─────────────────────────────┬───────────────┘
                │ CLI (argparse)              │ agent-config / hooks
                ▼                             ▼
┌──────────────────────────────┐   ┌──────────────────────────┐
│  MemoryStore (scoring/decay) │   │  extract (LLM distiller) │
└──────────────┬───────────────┘   └────────────┬─────────────┘
               │                               │
               ▼                               ▼
┌──────────────────────────────┐   ┌──────────────────────────┐
│  Backend: sqlite | json      │   │  LLM: openai | anthropic │
│  (stdlib sqlite3 / json)     │   │       | ollama (stdlib)  │
└──────────────────────────────┘   └──────────────────────────┘
```

## 开发

```bash
pip install -e ".[dev]"
ruff check src tests
pytest
```

测试覆盖双后端、排序/衰减数学、CLI 端到端流程与防御式 JSON 解析。CI 在 Python 3.9-3.12 上运行。

## 路线图

- [ ] 向量后端（本地、无重依赖）实现语义召回
- [ ] `oaim watch` —— 追踪日志/对话文件并随写随存
- [ ] 命名空间感知的过期/遗忘策略
- [ ] MCP server 模式，让任何 MCP 能力 Agent 原生使用
- [ ] pre-commit 风格 hook，在决策时刻即时存储

## 常见问题

**oaim 会把我的数据发出去吗？**
不会。`add`/`recall`/`search` 完全本地。只有 `extract` 会调用 LLM，且只调用你配置的提供商——用 Ollama 可连这一步也留在本机。

**能跨机器共享记忆吗？**
可以。用 JSON 后端，把 `.oaim/memories.json` 提交进 dotfiles 仓库或用你惯用的工具同步。

**够快吗？能放进 hook 吗？**
够。一次召回就是一条索引 SQLite 查询加几百行打分，通常个位数毫秒。

## License

MIT
