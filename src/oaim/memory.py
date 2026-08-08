"""Memory core: retrieval, ranking and decay.

The memory layer sits on top of a storage backend and adds what makes a
memory store useful rather than a key-value pile:

* query-aware scoring (keyword overlap, TF-style term weight)
* recency decay (exponential half-life)
* importance and access-frequency boosting
* namespace/type filtering during recall
"""

from __future__ import annotations

import builtins
import math
import re
from dataclasses import dataclass

from oaim.backends.base import BaseBackend
from oaim.types import Memory

# Decay half-life: after this many days, a memory's recency weight halves.
RECENCY_HALF_LIFE_DAYS = 30.0

# Scoring weights (sum to 1.0).
W_RELEVANCE = 0.55
W_RECENCY = 0.25
W_IMPORTANCE = 0.15
W_ACCESS = 0.05

_TOKEN_RE = re.compile(r"[\w\u4e00-\u9fff]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    """Split text into searchable tokens.

    English/ASCII words are kept whole; CJK text is additionally split
    into overlapping bigrams so short Chinese queries still match.
    """
    words = _TOKEN_RE.findall(text.lower())
    tokens: list[str] = []
    for word in words:
        tokens.append(word)
        if len(word) > 1 and any("\u4e00" <= ch <= "\u9fff" for ch in word):
            for i in range(len(word) - 1):
                tokens.append(word[i : i + 2])
    return tokens


def _recency_factor(age_seconds: float) -> float:
    """Exponential decay: 1.0 for fresh memories, ~0.5 after one half-life."""
    age_days = age_seconds / 86400.0
    return math.exp(-math.log(2) * age_days / RECENCY_HALF_LIFE_DAYS)


@dataclass
class RecallHit:
    memory: Memory
    score: float

    @property
    def id(self) -> str:
        return self.memory.id or ""

    @property
    def content(self) -> str:
        return self.memory.content


class MemoryStore:
    """High-level API used by the CLI and by embedding in agent tooling."""

    def __init__(self, backend: BaseBackend) -> None:
        self.backend = backend

    # -- writing ----------------------------------------------------------

    def remember(
        self,
        content: str,
        *,
        memory_type: str = "fact",
        namespace: str = "default",
        source: str = "cli",
        tags: builtins.list[str] | None = None,
        importance: float = 0.5,
    ) -> Memory:
        memory = Memory(
            content=content,
            type=memory_type,
            namespace=namespace,
            source=source,
            tags=tags or [],
            importance=importance,
        )
        return self.backend.add(memory)

    # -- reading ----------------------------------------------------------

    def recall(
        self,
        query: str,
        *,
        namespace: str | None = None,
        memory_type: str | None = None,
        limit: int = 5,
        boost_recency: bool = True,
    ) -> builtins.list[RecallHit]:
        """Return the best-matching memories for ``query``, ranked.

        Hits are scored with a blend of term overlap, recency, declared
        importance and how often the memory has been re-accessed.
        """
        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        # Pull a generous candidate window from the backend.
        candidates = self.backend.search(query_tokens, limit=max(limit * 8, 50))
        if namespace is not None:
            candidates = [m for m in candidates if m.namespace == namespace]
        if memory_type is not None:
            candidates = [m for m in candidates if m.type == memory_type]

        scored: list[RecallHit] = []
        for memory in candidates:
            score = self._score(memory, query_tokens, boost_recency=boost_recency)
            scored.append(RecallHit(memory=memory, score=score))

        scored.sort(key=lambda hit: hit.score, reverse=True)

        # Mark recalled memories as accessed so recency reflects real use.
        for hit in scored[:limit]:
            if hit.id:
                self.backend.touch(hit.id)

        return scored[:limit]

    def _score(
        self,
        memory: Memory,
        query_tokens: builtins.list[str],
        *,
        boost_recency: bool,
    ) -> float:
        haystack = tokenize(memory.content + " " + " ".join(memory.tags))
        haystack_counts: dict[str, int] = {}
        for token in haystack:
            haystack_counts[token] = haystack_counts.get(token, 0) + 1

        # Relevance: fraction of distinct query tokens present, weighted by
        # how often they occur in the memory (light TF).
        matched = 0.0
        for token in set(query_tokens):
            if token in haystack_counts:
                matched += min(1.0, haystack_counts[token] / 3.0)
        relevance = matched / max(1.0, len(set(query_tokens)))

        recency = _recency_factor(memory.age_seconds) if boost_recency else 1.0
        access = min(1.0, math.log1p(memory.access_count) / math.log1p(20))

        return (
            W_RELEVANCE * relevance
            + W_RECENCY * recency
            + W_IMPORTANCE * memory.importance
            + W_ACCESS * access
        )

    # -- convenience passthroughs -----------------------------------------

    def get(self, memory_id: str) -> Memory | None:
        return self.backend.get(memory_id)

    def list(
        self,
        namespace: str | None = None,
        memory_type: str | None = None,
        limit: int = 100,
    ) -> builtins.list[Memory]:
        return self.backend.list(namespace, memory_type, limit)

    def delete(self, memory_id: str) -> bool:
        return self.backend.delete(memory_id)

    def update(self, memory: Memory) -> Memory:
        return self.backend.update(memory)

    def export(self) -> builtins.list[dict]:
        return self.backend.export()

    def import_memories(self, records: builtins.list[dict]) -> int:
        return self.backend.import_memories(records)

    def stats(self) -> dict[str, object]:
        return self.backend.stats()

    def close(self) -> None:
        self.backend.close()
