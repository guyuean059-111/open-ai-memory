"""JSON-file storage backend.

A portable backend that keeps everything in a single human-readable JSON
file. Ideal for syncing memory via git, dotfiles or a personal vault.
"""

from __future__ import annotations

import builtins
import json
import os

from oaim.backends.base import BaseBackend
from oaim.types import Memory

_DEFAULT_FILE = os.path.join(".oaim", "memories.json")


class JsonBackend(BaseBackend):
    name = "json"

    def __init__(self, path: str | None = None) -> None:
        self.path = path or _DEFAULT_FILE
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        self._data: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        if os.path.exists(self.path):
            try:
                with open(self.path, encoding="utf-8") as fh:
                    records = json.load(fh)
                if isinstance(records, list):
                    for record in records:
                        if isinstance(record, dict) and record.get("id"):
                            self._data[str(record["id"])] = record
            except (json.JSONDecodeError, OSError):
                # A corrupt store should not silently destroy data.
                self._data = {}

    def _save(self) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(list(self._data.values()), fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # -- CRUD ------------------------------------------------------------

    def add(self, memory: Memory) -> Memory:
        self._data[str(memory.id)] = memory.to_dict()
        self._save()
        return memory

    def get(self, memory_id: str) -> Memory | None:
        record = self._data.get(memory_id)
        return Memory.from_dict(record) if record else None

    def list(
        self,
        namespace: str | None = None,
        memory_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> builtins.list[Memory]:
        items = [Memory.from_dict(r) for r in self._data.values()]
        if namespace is not None:
            items = [m for m in items if m.namespace == namespace]
        if memory_type is not None:
            items = [m for m in items if m.type == memory_type]
        items.sort(key=lambda m: m.created_at, reverse=True)
        return items[offset : offset + limit]

    def search(self, keywords: builtins.list[str], limit: int = 50) -> builtins.list[Memory]:
        if not keywords:
            return []
        lowered = [k.lower() for k in keywords]
        items: list[Memory] = []
        for record in self._data.values():
            haystack = (record.get("content", "") + " " + " ".join(record.get("tags", []))).lower()
            if any(k in haystack for k in lowered):
                items.append(Memory.from_dict(record))
        items.sort(key=lambda m: m.created_at, reverse=True)
        return items[:limit]

    def update(self, memory: Memory) -> Memory:
        if str(memory.id) not in self._data:
            raise KeyError(f"memory {memory.id!r} not found")
        self._data[str(memory.id)] = memory.to_dict()
        self._save()
        return memory

    def delete(self, memory_id: str) -> bool:
        existed = memory_id in self._data
        self._data.pop(memory_id, None)
        if existed:
            self._save()
        return existed

    def touch(self, memory_id: str) -> None:
        record = self._data.get(memory_id)
        if record is None:
            return
        from oaim.types import now_iso

        record["last_access_at"] = now_iso()
        record["access_count"] = int(record.get("access_count", 0)) + 1
        self._save()

    # -- bulk / introspection -------------------------------------------

    def stats(self) -> dict[str, object]:
        by_type: dict[str, int] = {}
        namespaces = set()
        for record in self._data.values():
            by_type[record.get("type", "fact")] = by_type.get(record.get("type", "fact"), 0) + 1
            namespaces.add(record.get("namespace", "default"))
        return {
            "backend": self.name,
            "path": self.path,
            "total": len(self._data),
            "namespaces": len(namespaces),
            "by_type": by_type,
        }

    def export(self) -> builtins.list[dict]:
        return [dict(record) for record in sorted(self._data.values(), key=lambda r: r["created_at"])]

    def import_memories(self, records: builtins.list[dict]) -> int:
        count = 0
        for record in records:
            try:
                memory = Memory.from_dict(record)
            except (TypeError, ValueError, KeyError):
                continue
            if str(memory.id) in self._data:
                continue
            self._data[str(memory.id)] = memory.to_dict()
            count += 1
        self._save()
        return count

    def close(self) -> None:
        pass
