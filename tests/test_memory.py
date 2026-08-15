"""Memory-layer tests: tokenization, decay and ranked recall."""

import pytest

from oaim.backends import create_backend
from oaim.memory import MemoryStore, _recency_factor, tokenize


@pytest.fixture
def store(tmp_path):
    backend = create_backend("sqlite", str(tmp_path / "m.db"))
    yield MemoryStore(backend)
    store_close(backend)


def store_close(backend):
    backend.close()


def test_tokenize_mixed_language():
    tokens = tokenize("deploy with docker compose 部署用docker")
    assert "deploy" in tokens
    assert "docker" in tokens
    assert "compose" in tokens
    # CJK bigrams are produced
    assert any(len(t) == 2 and "\u4e00" <= t[0] <= "\u9fff" for t in tokens)


def test_recency_decay():
    assert _recency_factor(0) == pytest.approx(1.0)
    # one half-life (~30 days) halves the factor
    assert _recency_factor(30 * 86400) == pytest.approx(0.5, abs=0.02)
    assert _recency_factor(90 * 86400) < 0.2


def test_recall_ranks_relevant_first(store):
    store.remember("user prefers pnpm over npm for package management", tags=["workflow"])
    store.remember("the api server runs on port 8080", tags=["deploy"])
    store.remember("ci pipeline runs ruff and pytest", tags=["ci"])

    hits = store.recall("package manager preference", limit=3)
    assert hits
    assert hits[0].content.startswith("user prefers pnpm")


def test_recall_respects_namespace(store):
    store.remember("work fact", namespace="work")
    store.remember("home fact", namespace="home")

    hits = store.recall("fact", namespace="work", limit=5)
    assert all(h.memory.namespace == "work" for h in hits)


def test_recall_touches_accessed_memories(store):
    store.remember("remember me please", namespace="default")
    store.recall("remember me please", limit=5)
    memory = store.list()[0]
    assert memory.access_count >= 1


def test_importance_boosts_older_memory(store):
    # An important but slightly less relevant memory should still surface.
    store.remember("the user's favorite editor is vim", importance=0.9)
    store.remember("vim motions confuse the user", importance=0.1)

    hits = store.recall("vim editor", limit=2)
    assert hits[0].content.startswith("the user's favorite editor")


def test_update_and_delete(store):
    memory = store.remember("old content")
    memory.content = "new content"
    store.update(memory)
    assert store.get(memory.id).content == "new content"
    assert store.delete(memory.id) is True
    assert store.get(memory.id) is None
