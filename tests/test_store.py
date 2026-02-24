"""Unit tests for InMemorySegmentStore."""

import pytest
from context_memory import Segment, InMemorySegmentStore


def test_add_and_get() -> None:
    store = InMemorySegmentStore()
    seg = Segment(id="1", text="Hello world")
    store.add(seg)
    assert store.get("1") == seg
    assert store.get("2") is None


def test_add_duplicate_id_raises() -> None:
    store = InMemorySegmentStore()
    store.add(Segment(id="1", text="First"))
    with pytest.raises(ValueError, match="already exists"):
        store.add(Segment(id="1", text="Second"))


def test_list_order() -> None:
    store = InMemorySegmentStore()
    store.add(Segment(id="a", text="A"))
    store.add(Segment(id="b", text="B"))
    store.add(Segment(id="c", text="C"))
    listed = store.list()
    assert [s.id for s in listed] == ["a", "b", "c"]


def test_query_keyword_overlap() -> None:
    store = InMemorySegmentStore()
    store.add(Segment(id="1", text="We decided to use the API for auth"))
    store.add(Segment(id="2", text="The UI will have a login button"))
    store.add(Segment(id="3", text="API rate limit is 100 per minute"))
    results = store.query("API auth", limit=5)
    ids = [s.id for s in results]
    assert "1" in ids
    assert "3" in ids
    assert len(results) <= 5
