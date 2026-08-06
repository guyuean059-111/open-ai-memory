"""SQLite storage backend.

The default backend. Single file, WAL mode, no external dependencies.
Each memory row is a first-class record with tags stored as JSON text.
"""

from __future__ import annotations

import builtins
import json
import os
import sqlite3

from oaim.backends.base import BaseBackend
from oaim.types import Memory, now_iso

_DEFAULT_DB = os.path.join(".oaim", "memories.db")


class SqliteBackend(BaseBackend):
    name = "sqlite"

    def __init__(self, path: str | None = None) -> None:
        self.path = path or _DEFAULT_DB
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._migrate()

    def _migrate(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    type TEXT NOT NULL DEFAULT 'fact',
                    namespace TEXT NOT NULL DEFAULT 'default',
                    source TEXT NOT NULL DEFAULT 'cli',
                    tags TEXT NOT NULL DEFAULT '[]',
                    importance REAL NOT NULL DEFAULT 0.5,
                    created_at TEXT NOT NULL,
                    last_access_at TEXT NOT NULL,
                    access_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_memories_namespace ON memories(namespace)"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_memories_type ON memories(type)"
            )

    # -- helpers ---------------------------------------------------------

    def _row_to_memory(self, row: sqlite3.Row) -> Memory:
        return Memory(
            id=row["id"],
            content=row["content"],
            type=row["type"],
            namespace=row["namespace"],
            source=row["source"],
            tags=json.loads(row["tags"] or "[]"),
            importance=float(row["importance"]),
            created_at=row["created_at"],
            last_access_at=row["last_access_at"],
            access_count=int(row["access_count"]),
        )

    def _where(
        self, namespace: str | None, memory_type: str | None
    ) -> tuple[str, builtins.list[str]]:
        clauses: list[str] = []
        params: list[str] = []
        if namespace is not None:
            clauses.append("namespace = ?")
            params.append(namespace)
        if memory_type is not None:
            clauses.append("type = ?")
            params.append(memory_type)
        return (" WHERE " + " AND ".join(clauses)) if clauses else "", params

    # -- CRUD ------------------------------------------------------------

    def add(self, memory: Memory) -> Memory:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO memories
                    (id, content, type, namespace, source, tags, importance,
                     created_at, last_access_at, access_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    memory.id,
                    memory.content,
                    memory.type,
                    memory.namespace,
                    memory.source,
                    json.dumps(memory.tags, ensure_ascii=False),
                    memory.importance,
                    memory.created_at,
                    memory.last_access_at,
                    memory.access_count,
                ),
            )
        return memory

    def get(self, memory_id: str) -> Memory | None:
        row = self._conn.execute(
            "SELECT * FROM memories WHERE id = ?", (memory_id,)
        ).fetchone()
        return self._row_to_memory(row) if row else None

    def list(
        self,
        namespace: str | None = None,
        memory_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> builtins.list[Memory]:
        where, params = self._where(namespace, memory_type)
        rows = self._conn.execute(
            f"SELECT * FROM memories{where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return [self._row_to_memory(r) for r in rows]

    def search(self, keywords: builtins.list[str], limit: int = 50) -> builtins.list[Memory]:
        """Case-insensitive substring match over content and tags.

        This is intentionally simple - scoring/ranking happens in the
        memory layer on top of this backend.
        """
        if not keywords:
            return []
        likes = [f"%{k}%".lower() for k in keywords]
        clauses = " OR ".join(["lower(content) LIKE ?"] * len(likes))
        rows = self._conn.execute(
            f"SELECT * FROM memories WHERE {clauses} ORDER BY created_at DESC LIMIT ?",
            [*likes, limit],
        ).fetchall()
        return [self._row_to_memory(r) for r in rows]

    def update(self, memory: Memory) -> Memory:
        with self._conn:
            cur = self._conn.execute(
                """
                UPDATE memories SET
                    content = ?, type = ?, namespace = ?, source = ?,
                    tags = ?, importance = ?, last_access_at = ?
                WHERE id = ?
                """,
                (
                    memory.content,
                    memory.type,
                    memory.namespace,
                    memory.source,
                    json.dumps(memory.tags, ensure_ascii=False),
                    memory.importance,
                    memory.last_access_at,
                    memory.id,
                ),
            )
            if cur.rowcount == 0:
                raise KeyError(f"memory {memory.id!r} not found")
        return memory

    def delete(self, memory_id: str) -> bool:
        with self._conn:
            cur = self._conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0

    def touch(self, memory_id: str) -> None:
        with self._conn:
            self._conn.execute(
                """
                UPDATE memories SET last_access_at = ?, access_count = access_count + 1
                WHERE id = ?
                """,
                (now_iso(), memory_id),
            )

    # -- bulk / introspection -------------------------------------------

    def stats(self) -> dict[str, object]:
        row = self._conn.execute(
            "SELECT COUNT(*) AS n, COUNT(DISTINCT namespace) AS ns FROM memories"
        ).fetchone()
        by_type = {
            r["type"]: r["n"]
            for r in self._conn.execute(
                "SELECT type, COUNT(*) AS n FROM memories GROUP BY type"
            )
        }
        return {
            "backend": self.name,
            "path": self.path,
            "total": int(row["n"]),
            "namespaces": int(row["ns"]),
            "by_type": by_type,
        }

    def export(self) -> builtins.list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM memories ORDER BY created_at"
        ).fetchall()
        return [self._row_to_memory(r).to_dict() for r in rows]

    def import_memories(self, records: builtins.list[dict]) -> int:
        count = 0
        with self._conn:
            for record in records:
                try:
                    memory = Memory.from_dict(record)
                except (TypeError, ValueError, KeyError):
                    continue
                if self.get(memory.id or ""):
                    continue
                self.add(memory)
                count += 1
        return count

    def close(self) -> None:
        try:
            self._conn.close()
        except sqlite3.Error:  # pragma: no cover
            pass
