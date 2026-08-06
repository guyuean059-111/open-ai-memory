"""Backend interface and factory."""

from __future__ import annotations

import builtins
from typing import TYPE_CHECKING

from oaim.types import Memory

if TYPE_CHECKING:
    pass

Backend = object  # type: ignore


class BaseBackend:
    """Minimal storage contract every backend must implement."""

    name = "base"

    def add(self, memory: Memory) -> Memory:
        raise NotImplementedError

    def get(self, memory_id: str) -> Memory | None:
        raise NotImplementedError

    def list(
        self,
        namespace: str | None = None,
        memory_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> builtins.list[Memory]:
        raise NotImplementedError

    def search(self, keywords: builtins.list[str], limit: int = 50) -> builtins.list[Memory]:
        raise NotImplementedError

    def update(self, memory: Memory) -> Memory:
        raise NotImplementedError

    def delete(self, memory_id: str) -> bool:
        raise NotImplementedError

    def touch(self, memory_id: str) -> None:
        """Mark a memory as accessed (updates recency + counter)."""
        raise NotImplementedError

    def stats(self) -> dict[str, object]:
        raise NotImplementedError

    def export(self) -> builtins.list[dict]:
        raise NotImplementedError

    def import_memories(self, records: builtins.list[dict]) -> int:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError


def create_backend(kind: str = "sqlite", path: str | None = None) -> BaseBackend:
    """Create a backend by name.

    ``kind`` may be "sqlite" (default, single-file db) or "json"
    (portable JSON store). ``path`` overrides the default location.
    """
    if kind == "sqlite":
        from oaim.backends.sqlite import SqliteBackend

        return SqliteBackend(path)
    if kind == "json":
        from oaim.backends.json import JsonBackend

        return JsonBackend(path)
    raise ValueError(f"unknown backend {kind!r}; expected 'sqlite' or 'json'")
