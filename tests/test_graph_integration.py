"""Integration test: flat vs graph retrieval — ask about other thread, graph returns full thread."""

import pytest
from context_memory import (
    Segment,
    InMemorySegmentStore,
    GraphSegmentStore,
    LastKTrajectory,
    build_context,
)


def test_flat_store_returns_matching_segments_only() -> None:
    """With InMemorySegmentStore, query for UI returns UI segments but not necessarily the full thread."""
    store = InMemorySegmentStore()
    store.add(Segment(id="api1", text="We decided the API will use REST"))
    store.add(Segment(id="api2", text="API auth with OAuth"))
    store.add(Segment(id="ui1", text="UI will have login button"))
    store.add(Segment(id="ui2", text="UI dashboard shows metrics"))
    traj = LastKTrajectory(k=2)
    traj.update("user: focus on API")
    result = build_context(
        store,
        traj,
        "What did we decide about the UI?",
        budget_tokens=5000,
        use_query_retrieval=True,
        use_graph=False,
    )
    ids = [s.id for s in result.segments]
    assert "ui1" in ids or "ui2" in ids


def test_graph_store_returns_full_ui_thread() -> None:
    """With GraphSegmentStore and use_graph=True, asking about UI should return both UI segments (connected by next)."""
    store = GraphSegmentStore()
    store.add(Segment(id="api1", text="We decided the API will use REST"))
    store.add(Segment(id="api2", text="API auth with OAuth"))
    store.add(Segment(id="ui1", text="UI will have login button"))
    store.add(Segment(id="ui2", text="UI dashboard shows metrics"))
    traj = LastKTrajectory(k=2)
    traj.update("user: focus on API")
    result = build_context(
        store,
        traj,
        "What did we decide about the UI?",
        budget_tokens=5000,
        use_query_retrieval=True,
        use_graph=True,
    )
    ids = [s.id for s in result.segments]
    # Both UI segments should appear (they are in one connected chain via next)
    assert "ui1" in ids
    assert "ui2" in ids
