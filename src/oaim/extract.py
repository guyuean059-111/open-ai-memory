"""Turn free-form conversation into structured, storable memories.

The extractor asks the configured LLM to read a transcript (or any text)
and pull out the pieces that are worth remembering long-term: stable facts
about the user or project, stated preferences, reusable skills and
situational context that matters later.

The model returns strict JSON; we parse defensively so a half-formatted
answer degrades gracefully instead of crashing the CLI.
"""

from __future__ import annotations

import json
import re

from oaim.llm import LLMClient, LLMError

_SYSTEM_PROMPT = (
    "You extract long-term memories from developer conversations. "
    "Read the transcript and return ONLY a JSON array of memories. "
    "Each item must be a JSON object with keys: "
    '"content" (string, the memory, written as a durable standalone sentence), '
    '"type" (one of "fact", "preference", "skill", "context"), '
    '"importance" (number 0-1, how valuable this is to remember long-term), '
    '"tags" (array of 1-4 short lowercase keywords). '
    "Skip transient chit-chat, greetings and trivialities. "
    "Return [] when nothing is worth remembering. "
    "Do not wrap the array in markdown fences."
)


def _extract_json_array(text: str) -> list | None:
    """Pull the first JSON array out of a model response."""
    # Strip markdown fences first - models love to add them.
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to the first balanced [...] block.
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return None


def extract_memories(
    text: str,
    client: LLMClient | None = None,
    *,
    max_tokens: int = 1200,
) -> list[dict]:
    """Extract candidate memory records from ``text``.

    Returns a list of dicts matching the ``Memory`` shape minus
    id/timestamps; the caller decides whether to store them.
    Raises ``LLMError`` when no usable provider is configured.
    """
    if not text or not text.strip():
        return []
    client = client or _lazy_client()
    response = client.complete(
        _SYSTEM_PROMPT,
        f"Transcript:\n{text[:20000]}",
        max_tokens=max_tokens,
    )
    records = _extract_json_array(response) or []
    cleaned: list[dict] = []
    for record in records:
        if not isinstance(record, dict):
            continue
        content = str(record.get("content", "")).strip()
        if not content:
            continue
        memory_type = str(record.get("type", "fact")).strip().lower()
        if memory_type not in ("fact", "preference", "skill", "context"):
            memory_type = "fact"
        try:
            importance = max(0.0, min(1.0, float(record.get("importance", 0.5))))
        except (TypeError, ValueError):
            importance = 0.5
        tags = record.get("tags", [])
        if not isinstance(tags, list):
            tags = []
        tags = [str(t).strip().lower()[:24] for t in tags if str(t).strip()][:4]
        cleaned.append(
            {
                "content": content,
                "type": memory_type,
                "importance": importance,
                "tags": tags,
            }
        )
    return cleaned


def _lazy_client() -> LLMClient:
    from oaim.llm import get_client

    try:
        return get_client()
    except LLMError:
        raise
