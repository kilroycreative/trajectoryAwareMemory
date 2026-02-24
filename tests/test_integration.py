"""Integration test: add segments, set trajectory, select, assert ordering and budget."""

import pytest
from context_memory import (
    Segment,
    InMemorySegmentStore,
    LastKTrajectory,
    KeywordRelevanceScorer,
    ContextSelector,
    QueryRetrieval,
    build_context,
    BuildContextResult,
)


def test_build_context_e2e() -> None:
    store = InMemorySegmentStore()
    store.add(Segment(id="1", text="We discussed the API design"))
    store.add(Segment(id="2", text="The UI mockups use blue buttons"))
    store.add(Segment(id="3", text="API will use REST"))
    traj = LastKTrajectory(k=3)
    traj.update("user: let's focus on API")
    result = build_context(
        store,
        traj,
        "What did we decide about the API?",
        budget_tokens=500,
        use_query_retrieval=True,
    )
    assert isinstance(result, BuildContextResult)
    assert result.total_tokens <= 500
    assert len(result.segments) >= 1
    # Query asks about API; trajectory is API-focused; segments 1 and 3 mention API
    ids = [s.id for s in result.segments]
    assert "1" in ids or "3" in ids
    # Serialized context is non-empty
    assert len(result.serialized_context()) > 0


def test_build_context_with_trajectory_shift() -> None:
    """User was on API; now asks about UI -> query retrieval should bring in UI segment."""
    store = InMemorySegmentStore()
    store.add(Segment(id="api1", text="API authentication will use OAuth"))
    store.add(Segment(id="ui1", text="The UI will have a dashboard and login screen"))
    store.add(Segment(id="api2", text="API rate limit is 100 per minute"))
    traj = LastKTrajectory(k=2)
    traj.update("user: focus on API only")
    result = build_context(
        store,
        traj,
        "What did we decide about the UI?",
        budget_tokens=500,
        use_query_retrieval=True,
    )
    ids = [s.id for s in result.segments]
    # UI segment should be retrieved when user asks about UI
    assert "ui1" in ids
