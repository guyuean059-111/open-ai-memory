"""Shared data types for oaim."""

from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

# Memory types. Kept deliberately small - they map to how a maintainer
# actually thinks about context: facts, preferences, skills and situational
# context.
MEMORY_TYPES = ("fact", "preference", "skill", "context")

_VALID_ID = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def now_iso() -> str:
    """Return current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:
    """Return a short unique id for a memory record."""
    return uuid.uuid4().hex[:12]


def valid_type(value: str) -> bool:
    return value in MEMORY_TYPES


@dataclass
class Memory:
    """A single long-term memory record."""

    content: str
    type: str = "fact"
    namespace: str = "default"
    source: str = "cli"
    tags: list[str] = field(default_factory=list)
    importance: float = 0.5
    id: str | None = None
    created_at: str = field(default_factory=now_iso)
    last_access_at: str = field(default_factory=now_iso)
    access_count: int = 0

    def __post_init__(self) -> None:
        if not self.id:
            self.id = new_id()
        if not valid_type(self.type):
            raise ValueError(
                f"invalid memory type {self.type!r}; expected one of {MEMORY_TYPES}"
            )
        if not 0.0 <= self.importance <= 1.0:
            raise ValueError(f"importance must be between 0 and 1, got {self.importance}")

    @property
    def age_seconds(self) -> float:
        """Age of the memory in seconds (based on creation time)."""
        try:
            created = datetime.fromisoformat(self.created_at)
            return max(0.0, time.time() - created.timestamp())
        except (ValueError, TypeError):
            return 0.0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "content": self.content,
            "type": self.type,
            "namespace": self.namespace,
            "source": self.source,
            "tags": list(self.tags),
            "importance": self.importance,
            "created_at": self.created_at,
            "last_access_at": self.last_access_at,
            "access_count": self.access_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Memory:
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)
