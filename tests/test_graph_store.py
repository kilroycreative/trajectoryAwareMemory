"""Unit tests for GraphSegmentStore."""

import pytest
from context_memory import Segment, GraphSegmentStore


def test_graph_store_add_creates_next_edges() -> None:
    store = GraphSegmentStore()
    store.add(Segment(id="1", text="First"))
    store.add(Segment(id="2", text="Second"))
    store.add(Segment(id="3", text="Third"))
    assert store.get("1") is not None
    assert store.get("2") is not None
    assert store.get("3") is not None
    # next edges: 1->2, 2->3
    sub = store.get_subgraph(["2"], max_hops=1)
    ids = [s.id for s in sub]
    assert "2" in ids
    assert "1" in ids or "3" in ids  # at least one neighbor


def test_get_subgraph_single_node() -> None:
    store = GraphSegmentStore()
    store.add(Segment(id="a", text="Only"))
    sub = store.get_subgraph(["a"], max_hops=0)
    assert len(sub) == 1
    assert sub[0].id == "a"


def test_get_connected_component() -> None:
    store = GraphSegmentStore()
    store.add(Segment(id="1", text="One"))
    store.add(Segment(id="2", text="Two"))
    store.add(Segment(id="3", text="Three"))
    comp = store.get_connected_component("2", max_hops=2)
    assert len(comp) == 3
    assert all(s.id in ("1", "2", "3") for s in comp)


def test_query_subgraph_returns_threads() -> None:
    store = GraphSegmentStore()
    store.add(Segment(id="api1", text="API design discussion"))
    store.add(Segment(id="api2", text="API rate limit"))
    store.add(Segment(id="ui1", text="UI login screen"))
    store.add(Segment(id="ui2", text="UI dashboard"))
    subgraphs = store.query_subgraph("UI", limit=5, max_hops=1)
    assert len(subgraphs) >= 1
    flat = [s for sub in subgraphs for s in sub]
    ids = [s.id for s in flat]
    assert "ui1" in ids
    assert "ui2" in ids


def test_add_edge() -> None:
    store = GraphSegmentStore()
    store.add(Segment(id="a", text="A"))
    store.add(Segment(id="b", text="B"))
    store.add_edge("a", "same_topic", "b")
    sub = store.get_subgraph(["a"], max_hops=1)
    assert len(sub) == 2
    assert {s.id for s in sub} == {"a", "b"}
