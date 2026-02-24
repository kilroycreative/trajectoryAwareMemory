"""Unit tests for ContextSelector."""

import pytest
from context_memory import (
    Segment,
    InMemorySegmentStore,
    LastKTrajectory,
    KeywordRelevanceScorer,
    ContextSelector,
)


def test_select_empty_store() -> None:
    store = InMemorySegmentStore()
    traj = LastKTrajectory(k=2)
    traj.update("user: focus on API")
    scorer = KeywordRelevanceScorer()
    selector = ContextSelector(scorer)
    segments, total = selector.select(store, traj.current(), "what about rate limits?", 1000)
    assert segments == ()
    assert total == 0


def test_select_respects_budget() -> None:
    store = InMemorySegmentStore()
    for i in range(10):
        store.add(Segment(id=str(i), text="x" * 40))  # ~10 tokens each
    traj = LastKTrajectory(k=1)
    traj.update("user: tell me about 0 and 1")
    scorer = KeywordRelevanceScorer()
    selector = ContextSelector(scorer)
    # All segments have no keyword overlap with "0 and 1" except we have digits in id; text is "xxx..."
    # So we get some segments by order. Budget 50 tokens -> at most 5 segments of 10 each
    segments, total = selector.select(store, traj.current(), "current message", 50)
    assert total <= 50
    assert len(segments) <= 5


def test_select_orders_by_relevance() -> None:
    store = InMemorySegmentStore()
    store.add(Segment(id="1", text="We chose the API for authentication"))
    store.add(Segment(id="2", text="The weather is nice"))
    store.add(Segment(id="3", text="API rate limits are 100 per minute"))
    traj = LastKTrajectory(k=1)
    traj.update("user: API")
    scorer = KeywordRelevanceScorer()
    selector = ContextSelector(scorer)
    segments, _ = selector.select(store, traj.current(), "what about API?", 500)
    ids = [s.id for s in segments]
    # Segments 1 and 3 contain "API"; they should come before 2
    assert "2" not in ids or ids.index("1") < ids.index("2") or ids.index("3") < ids.index("2")
