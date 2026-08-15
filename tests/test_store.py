"""Backend CRUD tests, run against both sqlite and json backends."""

import pytest

from oaim.backends import create_backend
from oaim.types import Memory


@pytest.fixture
def backend(tmp_path, request):
    kind = request.param
    path = str(tmp_path / "store" / ("memories." + ("db" if kind == "sqlite" else "json")))
    store = create_backend(kind, path)
    yield store
    store.close()


@pytest.mark.parametrize("backend", ["sqlite", "json"], indirect=True)
def test_add_and_get(backend):
    memory = Memory(content="user prefers pnpm", type="preference", tags=["workflow"])
    stored = backend.add(memory)
    fetched = backend.get(memory.id)
    assert fetched is not None
    assert fetched.content == "user prefers pnpm"
    assert fetched.type == "preference"
    assert fetched.tags == ["workflow"]
    assert stored.id == memory.id


@pytest.mark.parametrize("backend", ["sqlite", "json"], indirect=True)
def test_list_filters(backend):
    backend.add(Memory(content="a", namespace="work", type="fact"))
    backend.add(Memory(content="b", namespace="home", type="fact"))
    backend.add(Memory(content="c", namespace="work", type="skill"))

    work = backend.list(namespace="work")
    assert {m.content for m in work} == {"a", "c"}

    skills = backend.list(memory_type="skill")
    assert [m.content for m in skills] == ["c"]

    both = backend.list(namespace="work", memory_type="fact")
    assert [m.content for m in both] == ["a"]


@pytest.mark.parametrize("backend", ["sqlite", "json"], indirect=True)
def test_search_matches_content_and_tags(backend):
    backend.add(Memory(content="deploy uses docker compose", tags=["deploy"]))
    backend.add(Memory(content="api rate limit is 100/min"))

    hits = backend.search(["docker"])
    assert len(hits) == 1
    assert "docker" in hits[0].content

    hits = backend.search(["deploy"])
    assert len(hits) == 1


@pytest.mark.parametrize("backend", ["sqlite", "json"], indirect=True)
def test_update_delete_touch(backend):
    memory = backend.add(Memory(content="old text"))
    memory.content = "new text"
    backend.update(memory)
    assert backend.get(memory.id).content == "new text"

    backend.touch(memory.id)
    after = backend.get(memory.id)
    assert after.access_count == 1

    assert backend.delete(memory.id) is True
    assert backend.get(memory.id) is None
    assert backend.delete(memory.id) is False


@pytest.mark.parametrize("backend", ["sqlite", "json"], indirect=True)
def test_export_import_roundtrip(tmp_path, backend):
    backend.add(Memory(content="one", namespace="a"))
    backend.add(Memory(content="two", namespace="b", type="preference"))

    records = backend.export()
    assert len(records) == 2

    fresh = create_backend(backend.name, str(tmp_path / "fresh" / "m"))
    imported = fresh.import_memories(records)
    assert imported == 2
    assert fresh.stats()["total"] == 2
    fresh.close()


def test_import_skips_duplicates(tmp_path):
    path = str(tmp_path / "memories.db")
    store = create_backend("sqlite", path)
    store.add(Memory(content="first", id="dup"))
    imported = store.import_memories([{"id": "dup", "content": "first", "type": "fact"}, {"id": "new", "content": "second", "type": "fact"}])
    assert imported == 1
    assert store.stats()["total"] == 2
    store.close()
