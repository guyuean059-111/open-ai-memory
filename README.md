# oaim · open-ai-memory

Cross-agent **long-term memory** for AI coding agents and CLI workflows.

`oaim` gives every agent you use - Claude Code, Cursor, Codex, plain shell
sessions - the same persistent, searchable memory. Store what you learn
once, recall it anywhere. **Local-first, model-agnostic, zero runtime
dependencies.**

![CI](https://img.shields.io/github/actions/workflow/status/guyuean059-111/open-ai-memory/ci.yml?branch=main&label=CI)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/github/license/guyuean059-111/open-ai-memory)
![PyPI](https://img.shields.io/pypi/v/oaim)

**English** | [简体中文](README.zh-CN.md)

---

## Why

AI coding agents are incredibly useful and completely amnesic. Every new
session starts from zero: your preferences, your project conventions, your
past decisions - gone. The memory features built into individual tools are
locked to that tool, and your context lives in someone else's cloud.

`oaim` is a **neutral memory layer** that sits *underneath* all of your
tools:

- **One memory, every agent** - store from the CLI, recall from Claude
  Code, Cursor, Codex, or a plain terminal.
- **Local-first** - SQLite or a portable JSON file, on your disk, under
  your control. No account, no telemetry, no lock-in.
- **Model-agnostic** - works with OpenAI, Anthropic, DeepSeek, Ollama, or
  no LLM at all.
- **Zero runtime dependencies** - pure Python standard library. Install
  and go.

## Install

```bash
pip install oaim
```

That's it. No config file, no daemon, no cloud account.

## Quick start

```bash
# 1. Initialize a store in the current directory
oaim init

# 2. Store a durable fact
oaim add "user prefers pnpm over npm" --type preference --tags workflow

# 3. Recall it in any session, from any tool
oaim recall "pnpm"
# 1. [preference] user prefers pnpm over npm (0.62 / default)

# 4. Never start a blank session again
```

## Command reference

| Command | Description |
| --- | --- |
| `oaim init` | initialize a memory store (`.oaim/` in cwd) |
| `oaim add <text>` | store a memory (`--type`, `--namespace`, `--tags`, `--source`, `--importance`) |
| `oaim recall <query>` | ranked retrieval, best match first (`-n`, `--namespace`, `--type`) |
| `oaim list` | list memories (`--namespace`, `--type`, `--limit`) |
| `oaim show <id>` | full record incl. provenance and access stats |
| `oaim update <id>` | edit content, type, tags or importance |
| `oaim delete <id>` | remove a memory |
| `oaim search <keyword>` | plain substring search |
| `oaim extract` | LLM-extract memories from a transcript (`--file`, `--stdin`, `--dry-run`) |
| `oaim export` | export everything (`--format json\|md`, `--out`) |
| `oaim import <file>` | import a JSON export (duplicates skipped) |
| `oaim stats` | store statistics |
| `oaim doctor` | environment check (storage, LLM provider) |
| `oaim agent-config` | emit integration snippets for Claude/Cursor/shell |

## How recall works

`oaim recall` is not a dumb substring grep. Each candidate is scored with:

- **relevance** - term overlap with a light TF weighting (CJK-friendly
  bigram tokenizer included)
- **recency** - exponential decay with a 30-day half-life
- **importance** - the weight you set when storing
- **access frequency** - memories you keep coming back to float up

The ranking blend:

```
score = 0.55 * relevance + 0.25 * recency + 0.15 * importance + 0.05 * access
```

## Turning transcripts into memories

Paste a conversation and let `oaim` distil it into durable memories:

```bash
oaim extract --file chat-transcript.md --dry-run   # preview first
oaim extract --file chat-transcript.md             # store what it found
```

The extractor asks the configured LLM to return structured memories
(facts, preferences, skills, context) as JSON and parses the answer
defensively - a half-formatted response degrades gracefully instead of
crashing. See [docs/llm.md](docs/llm.md) for provider setup.

## Storage backends

| Backend | Default path | Use when |
| --- | --- | --- |
| `sqlite` | `.oaim/memories.db` | default; fast, transactional, WAL |
| `json` | `.oaim/memories.json` | you want a portable, human-readable, git-friendly file |

```bash
oaim --backend json init
oaim --backend json add "this goes into a plain JSON file"
```

## Agent integration

### Claude Code

```bash
oaim agent-config claude
```

Prints a ready-to-paste `CLAUDE.md` block plus an optional hook that
snapshots every session into memory automatically.

### Cursor

```bash
oaim agent-config cursor
```

Prints a `.cursor/rules` snippet so the model recalls before answering and
records new preferences as it discovers them.

### Shell

```bash
oaim agent-config shell --out ~/.config/oaim/shell-integration.sh
echo 'source ~/.config/oaim/shell-integration.sh' >> ~/.bashrc
```

Gives you `remember`, `whatdidyousay` and `forget` as plain shell
functions - the smallest possible memory layer for a terminal-only setup.

## How it compares

| | oaim | ai-memory (Rust) | built-in agent memory |
| --- | --- | --- | --- |
| Works across agents | ✅ any tool | ⚠️ single vendor | ❌ per-tool |
| Storage backends | SQLite + JSON | single | vendor-specific |
| Model provider | OpenAI / Anthropic / Ollama / compatible | vendor-tied | n/a |
| Zero runtime deps | ✅ stdlib only | cargo toolchain | n/a |
| Local-only mode | ✅ full | partial | ❌ |

## Architecture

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

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
pytest
```

Tests cover both backends, the ranking/decay math, CLI end-to-end flows
and defensive JSON parsing. CI runs them on Python 3.9-3.12.

## Roadmap

- [ ] Vector backend (local, no heavy deps) for semantic recall
- [ ] `oaim watch` - tail a log/transcript and store as it grows
- [ ] Namespace-aware expiry / forgetting policies
- [ ] MCP server mode so any MCP-capable agent can use it natively
- [ ] Pre-commit style hooks for storing decisions at decision time

## FAQ

**Does oaim send my data anywhere?**
No. `add`/`recall`/`search` are fully local. Only `extract` calls an LLM,
and only with the provider you configure - use Ollama to keep even that
on-machine.

**Can I share memory between machines?**
Yes - use the JSON backend, commit `.oaim/memories.json` to a dotfiles
repo or sync it with your preferred tool.

**Is it fast enough for hooks?**
Yes. A recall is a single indexed SQLite query plus scoring over a few
hundred rows - typically single-digit milliseconds.

## License

MIT
