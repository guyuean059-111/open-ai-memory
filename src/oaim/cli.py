"""Command line interface for oaim."""

from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap

from oaim import __version__
from oaim.backends import create_backend
from oaim.memory import MemoryStore
from oaim.types import MEMORY_TYPES, Memory

try:
    from oaim.llm import get_client  # noqa: F401
    HAS_LLM = True
except Exception:  # pragma: no cover - import safety
    HAS_LLM = False

# ANSI colors - only when stdout is a tty.
_USE_COLOR = sys.stdout.isatty()


def _c(code: str, text: str) -> str:
    if not _USE_COLOR:
        return text
    return f"\x1b[{code}m{text}\x1b[0m"


def _green(text: str) -> str:
    return _c("32", text)


def _dim(text: str) -> str:
    return _c("90", text)


def _yellow(text: str) -> str:
    return _c("33", text)


def _red(text: str) -> str:
    return _c("31", text)


# --------------------------------------------------------------------------
# store bootstrap
# --------------------------------------------------------------------------


def _open_store(args: argparse.Namespace) -> MemoryStore:
    backend = create_backend(kind=args.backend, path=args.path)
    return MemoryStore(backend)


def _default_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="oaim",
        description="Cross-agent long-term memory for AI coding agents and CLI workflows.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(
            """\
            examples:
              oaim init
              oaim add "user prefers pnpm over npm" --type preference --tags workflow
              oaim recall "what package manager does the user prefer"
              oaim extract --file transcript.md
              oaim export --format md --out memories.md
            """
        ),
    )
    parser.add_argument("--version", action="version", version=f"oaim {__version__}")
    parser.add_argument(
        "--backend",
        choices=("sqlite", "json"),
        default=os.environ.get("OAIM_BACKEND", "sqlite"),
        help="storage backend (default: sqlite; env: OAIM_BACKEND)",
    )
    parser.add_argument(
        "--path",
        default=None,
        help="override the storage file location (default: .oaim/ in cwd)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    return parser, sub


def _add_common_filter(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--namespace", default=None, help="filter by namespace")
    parser.add_argument("--type", dest="memory_type", default=None, choices=MEMORY_TYPES)


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------


def cmd_init(args: argparse.Namespace) -> int:
    store = _open_store(args)
    stats = store.stats()
    store.close()
    print(_green(f"initialized {stats['backend']} store at {stats['path']}"))
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    if not args.content.strip():
        print(_red("error: content must not be empty"), file=sys.stderr)
        return 2
    store = _open_store(args)
    memory = store.remember(
        args.content.strip(),
        memory_type=args.memory_type,
        namespace=args.namespace or "default",
        source=args.source,
        tags=args.tags,
        importance=args.importance,
    )
    store.close()
    print(_green(f"stored {memory.type} memory {memory.id} in '{memory.namespace}'"))
    return 0


def cmd_recall(args: argparse.Namespace) -> int:
    store = _open_store(args)
    hits = store.recall(
        args.query,
        namespace=args.namespace,
        memory_type=args.memory_type,
        limit=args.limit,
    )
    store.close()
    if not hits:
        print(_yellow("no memories matched"))
        print(_dim("hint: use keywords that appear in a stored memory"))
        return 0
    for i, hit in enumerate(hits, 1):
        m = hit.memory
        score = f"{hit.score:.2f}"
        print(f"{i}. {_green('[' + m.type + ']')} {m.content} {_dim(f'({score} / {m.namespace})')}")
        if m.tags:
            print(f"   {_dim('tags: ' + ', '.join(m.tags))}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    store = _open_store(args)
    memories = store.list(
        namespace=args.namespace, memory_type=args.memory_type, limit=args.limit
    )
    store.close()
    if not memories:
        print(_yellow("no memories found"))
        return 0
    for m in memories:
        print(f"{m.id}  {_green('[' + m.type + ']')} {m.content} {_dim(f'({m.namespace})')}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    store = _open_store(args)
    memory = store.get(args.memory_id)
    store.close()
    if memory is None:
        print(_red(f"memory {args.memory_id!r} not found"), file=sys.stderr)
        return 1
    _print_memory(memory)
    return 0


def _print_memory(memory: Memory) -> None:
    print(f"id:           {memory.id}")
    print(f"type:         {memory.type}")
    print(f"namespace:    {memory.namespace}")
    print(f"source:       {memory.source}")
    print(f"importance:   {memory.importance}")
    print(f"tags:         {', '.join(memory.tags) or '-'}")
    print(f"created:      {memory.created_at}")
    print(f"last access:  {memory.last_access_at}")
    print(f"access count: {memory.access_count}")
    print(f"content:      {memory.content}")


def cmd_update(args: argparse.Namespace) -> int:
    store = _open_store(args)
    memory = store.get(args.memory_id)
    if memory is None:
        store.close()
        print(_red(f"memory {args.memory_id!r} not found"), file=sys.stderr)
        return 1
    if args.content is not None:
        memory.content = args.content
    if args.memory_type is not None:
        memory.type = args.memory_type
    if args.tags is not None:
        memory.tags = args.tags
    if args.importance is not None:
        memory.importance = args.importance
    store.update(memory)
    store.close()
    print(_green(f"updated memory {memory.id}"))
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    store = _open_store(args)
    removed = store.delete(args.memory_id)
    store.close()
    if not removed:
        print(_red(f"memory {args.memory_id!r} not found"), file=sys.stderr)
        return 1
    print(_green(f"deleted memory {args.memory_id}"))
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    store = _open_store(args)
    memories = store.backend.search([args.keyword], limit=args.limit)
    store.close()
    if not memories:
        print(_yellow(f"no results for {args.keyword!r}"))
        return 0
    for m in memories:
        print(f"{m.id}  {_green('[' + m.type + ']')} {m.content}")
    return 0


def cmd_extract(args: argparse.Namespace) -> int:
    if args.file:
        try:
            with open(args.file, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            print(_red(f"cannot read {args.file}: {exc}"), file=sys.stderr)
            return 1
    elif args.stdin:
        text = sys.stdin.read()
    else:
        print(_red("provide --file or --stdin"), file=sys.stderr)
        return 2

    try:
        from oaim.extract import extract_memories

        records = extract_memories(text)
    except Exception as exc:  # LLMError and friends
        print(_red(f"extraction failed: {exc}"), file=sys.stderr)
        print(_dim("hint: set OAIM_LLM_PROVIDER/keys or start Ollama (see docs/llm.md)"), file=sys.stderr)
        return 1

    if not records:
        print(_yellow("nothing worth remembering found in the input"))
        return 0

    if args.dry_run:
        for record in records:
            print(
                f"- {_green('[' + record['type'] + ']')} "
                f"{record['content']} {_dim('(' + str(record['importance']) + ')')}"
            )
        print(_dim(f"\n{len(records)} candidate(s), --dry-run: nothing stored"))
        return 0

    store = _open_store(args)
    stored = 0
    for record in records:
        store.remember(
            record["content"],
            memory_type=record["type"],
            namespace=args.namespace or "default",
            source="extract",
            tags=record["tags"],
            importance=record["importance"],
        )
        stored += 1
    store.close()
    print(_green(f"stored {stored} extracted memories"))
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    store = _open_store(args)
    stats = store.stats()
    store.close()
    print(f"backend:     {stats['backend']}")
    print(f"path:        {stats['path']}")
    print(f"total:       {stats['total']}")
    print(f"namespaces:  {stats['namespaces']}")
    by_type = stats.get("by_type", {})
    for memory_type in MEMORY_TYPES:
        if by_type.get(memory_type):
            print(f"  {memory_type}: {by_type[memory_type]}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    store = _open_store(args)
    records = store.export()
    store.close()

    if args.format == "json":
        output = json.dumps(records, ensure_ascii=False, indent=2) + "\n"
    elif args.format == "md":
        lines = ["# oaim memory export", ""]
        for record in records:
            lines.append(f"## {record['type']} ({record['namespace']})")
            lines.append("")
            lines.append(record["content"])
            if record.get("tags"):
                lines.append("")
                lines.append(f"tags: {', '.join(record['tags'])}")
            lines.append("")
        output = "\n".join(lines)
    else:  # pragma: no cover - argparse constrains
        output = ""

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(output)
        print(_green(f"exported {len(records)} memories to {args.out}"))
    else:
        sys.stdout.write(output)
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    try:
        with open(args.file, encoding="utf-8") as fh:
            records = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(_red(f"cannot import {args.file}: {exc}"), file=sys.stderr)
        return 1
    if not isinstance(records, list):
        print(_red("import file must contain a JSON array of memories"), file=sys.stderr)
        return 2
    store = _open_store(args)
    imported = store.backend.import_memories(records)
    store.close()
    print(_green(f"imported {imported} memories (skipped {len(records) - imported} duplicates)"))
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    ok = True

    def check(label: str, status: bool, detail: str = "") -> None:
        nonlocal ok
        mark = _green("ok  ") if status else _red("FAIL")
        if not status:
            ok = False
        print(f"{mark} {label} {_dim(detail)}")

    check("python >= 3.9", sys.version_info >= (3, 9), sys.version.split()[0])
    try:
        store = _open_store(args)
        stats = store.stats()
        store.close()
        check(f"storage ({stats['backend']})", True, str(stats["path"]))
    except Exception as exc:  # pragma: no cover - environment dependent
        check("storage", False, str(exc))

    try:
        from oaim.llm import detect_provider

        provider = detect_provider()
        check("llm provider", True, provider)
    except Exception as exc:  # pragma: no cover
        check("llm provider", False, str(exc))

    print()
    print("oaim " + __version__)
    return 0 if ok else 1


def cmd_agent_config(args: argparse.Namespace) -> int:
    """Emit an integration snippet so an agent can talk to oaim."""
    if args.target == "claude":
        content = _claude_config()
    elif args.target == "cursor":
        content = _cursor_config()
    else:
        content = _shell_config()
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(content)
        print(_green(f"wrote {args.target} integration to {args.out}"))
    else:
        sys.stdout.write(content)
    return 0


def _claude_config() -> str:
    return textwrap.dedent(
        """\
        # oaim integration for Claude Code
        #
        # 1) Add this block to CLAUDE.md (or a project memory file):
        #
        #   ## Long-term memory (oaim)
        #   Before answering questions about the user or project history,
        #   run:  oaim recall "<question>"
        #   After significant decisions or discovered preferences, run:
        #   oaim add "<durable fact>" --type fact --source claude
        #
        # 2) Optional: install a hook so every session snapshots itself.
        #    Put this in .claude/settings.json:
        #
        #   {
        #     "hooks": {
        #       "Stop": [
        #         { "hooks": [
        #             { "type": "command",
        #               "command": "oaim extract --stdin --namespace claude >> /dev/null 2>&1",
        #               "source": "oaim" }
        #         ] }
        #     ]
        #   }
        #
        # 3) Verify with: oaim doctor
        """
    )


def _cursor_config() -> str:
    return textwrap.dedent(
        """\
        # oaim integration for Cursor
        #
        # 1) Add a global rule (User Rules in Cursor settings) or a
        #    .cursor/rules/oaim.mdc project rule:
        #
        #   ---
        #   description: Use oaim long-term memory before answering
        #   ---
        #   When the question involves the user's history, preferences or
        #   past decisions, first run: oaim recall "<question>"
        #   When the session discovers a durable preference or decision,
        #   record it: oaim add "<durable fact>" --source cursor
        #
        # 2) oaim stores everything locally in .oaim/ - no data leaves
        #    your machine unless you export it yourself.
        """
    )


def _shell_config() -> str:
    return textwrap.dedent(
        """\
        # oaim shell integration - source this file from your .bashrc/.zshrc
        #
        #   echo 'source ~/.config/oaim/shell-integration.sh' >> ~/.bashrc
        #
        # Provides: remember, whatdidyousay, forget

        remember() {
          # remember <text> [--type fact|preference|skill|context] [--tags a,b]
          oaim add "$1" "${@:2}" --source shell
        }

        whatdidyousay() {
          # whatdidyousay <query> [count]
          local n="${2:-5}"
          oaim recall "$1" -n "$n"
        }

        forget() {
          oaim delete "$1"
        }
        """
    )


# --------------------------------------------------------------------------
# parser wiring
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser, sub = _default_parser()

    p = sub.add_parser("init", help="initialize a memory store")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("add", help="store a memory")
    p.add_argument("content", help="the memory text")
    p.add_argument("--type", dest="memory_type", choices=MEMORY_TYPES, default="fact")
    p.add_argument("--namespace", default="default")
    p.add_argument("--source", default="cli")
    p.add_argument("--tags", default="", help="comma-separated tags")
    p.add_argument("--importance", type=float, default=0.5, help="0.0-1.0")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("recall", help="retrieve relevant memories")
    p.add_argument("query")
    p.add_argument("-n", "--limit", type=int, default=5)
    _add_common_filter(p)
    p.set_defaults(func=cmd_recall)

    p = sub.add_parser("list", help="list memories")
    p.add_argument("--limit", type=int, default=100)
    _add_common_filter(p)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="show a single memory")
    p.add_argument("memory_id")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("update", help="edit a memory")
    p.add_argument("memory_id")
    p.add_argument("--content", default=None)
    p.add_argument("--type", dest="memory_type", choices=MEMORY_TYPES, default=None)
    p.add_argument("--tags", default=None, help="comma-separated tags")
    p.add_argument("--importance", type=float, default=None)
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("delete", help="delete a memory")
    p.add_argument("memory_id")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("search", help="plain keyword search")
    p.add_argument("keyword")
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("extract", help="extract memories from a transcript via LLM")
    p.add_argument("--file", default=None, help="read transcript from file")
    p.add_argument("--stdin", action="store_true", help="read transcript from stdin")
    p.add_argument("--namespace", default="default")
    p.add_argument("--dry-run", action="store_true", help="show candidates, store nothing")
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("stats", help="store statistics")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("export", help="export all memories")
    p.add_argument("--format", choices=("json", "md"), default="json")
    p.add_argument("--out", default=None, help="write to file instead of stdout")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("import", help="import memories from a JSON export")
    p.add_argument("file")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("doctor", help="check the environment")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("agent-config", help="emit an agent integration snippet")
    p.add_argument("target", choices=("claude", "cursor", "shell"))
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_agent_config)

    return parser


def _parse_tags(raw: str) -> list[str]:
    return [t.strip() for t in raw.split(",") if t.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Normalize --tags into lists for commands that accept them.
    if hasattr(args, "tags") and isinstance(args.tags, str) and args.tags:
        args.tags = _parse_tags(args.tags)
    elif hasattr(args, "tags") and isinstance(args.tags, str):
        args.tags = []

    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130
    except Exception as exc:  # user-facing errors, not bugs
        print(_red(f"error: {exc}"), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
