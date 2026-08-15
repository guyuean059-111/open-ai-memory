"""Extraction tests - JSON parsing robustness, no network needed."""

from oaim.extract import _extract_json_array, extract_memories


class FakeClient:
    def __init__(self, response: str):
        self.response = response

    def complete(self, system, user, *, max_tokens=1024):
        return self.response


def test_extract_json_plain():
    response = '[{"content": "user uses pnpm", "type": "preference", "importance": 0.8, "tags": ["workflow"]}]'
    assert _extract_json_array(response) is not None


def test_extract_json_fenced():
    response = '```json\n[{"content": "a", "type": "fact", "importance": 0.5, "tags": []}]\n```'
    assert _extract_json_array(response) == [
        {"content": "a", "type": "fact", "importance": 0.5, "tags": []}
    ]


def test_extract_json_embedded():
    response = 'Sure! Here you go: [{"content": "b", "type": "fact", "importance": 0.5, "tags": []}] Hope that helps!'
    assert _extract_json_array(response) == [
        {"content": "b", "type": "fact", "importance": 0.5, "tags": []}
    ]


def test_extract_json_garbage():
    assert _extract_json_array("the model went off the rails") is None


def test_extract_memories_cleans_records():
    client = FakeClient(
        '[{"content": "  keep me  ", "type": "FACT", "importance": 9.0, "tags": ["A", "b", "c", "d", "e", "f"]},'
        ' {"content": "", "type": "fact", "importance": 0.5, "tags": []},'
        ' "not an object"]'
    )
    records = extract_memories("ignored input", client=client)
    assert len(records) == 1
    record = records[0]
    assert record["content"] == "keep me"
    assert record["type"] == "fact"  # normalized
    assert record["importance"] == 1.0  # clamped
    assert len(record["tags"]) == 4  # capped


def test_extract_memories_empty_input():
    assert extract_memories("   ", client=FakeClient("[]")) == []
