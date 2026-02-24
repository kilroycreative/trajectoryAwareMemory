"""
Trajectory shift evaluation: two-thread dialogue, user asks about the other thread.
Measures whether we retrieve the full target thread (API or UI).
"""

from context_memory import (
    Segment,
    InMemorySegmentStore,
    GraphSegmentStore,
    LastKTrajectory,
    build_context,
)


def build_two_thread_dialogue(use_graph: bool = False):
    """Build a store with two clear threads: API (ids api1, api2) and UI (ui1, ui2)."""
    if use_graph:
        store = GraphSegmentStore()
    else:
        store = InMemorySegmentStore()
    store.add(Segment(id="api1", text="We decided the API will use REST and JSON."))
    store.add(Segment(id="api2", text="API authentication will use OAuth2 and rate limit 100/min."))
    store.add(Segment(id="ui1", text="The UI will have a login screen and dashboard."))
    store.add(Segment(id="ui2", text="UI theme will be dark mode with blue accents."))
    return store


def run_trajectory_shift_eval(
    use_graph: bool = False,
    budget_tokens: int = 5000,
) -> dict:
    """
    Scenario: trajectory was on API; user asks "What did we decide about the UI?"
    Returns metrics: retrieved_ui_count (0, 1, or 2), retrieved_both_ui (bool), segment_ids.
    """
    store = build_two_thread_dialogue(use_graph=use_graph)
    traj = LastKTrajectory(k=3)
    traj.update("user: focus on the API only")
    result = build_context(
        store,
        traj,
        "What did we decide about the UI?",
        budget_tokens=budget_tokens,
        use_query_retrieval=True,
        use_graph=use_graph,
    )
    ids = [s.id for s in result.segments]
    ui_ids = [i for i in ids if i.startswith("ui")]
    return {
        "retrieved_ui_count": len(ui_ids),
        "retrieved_both_ui": set(ui_ids) >= {"ui1", "ui2"},
        "segment_ids": ids,
        "total_tokens": result.total_tokens,
    }


def main() -> None:
    print("Trajectory shift eval: user was on API, asks about UI\n")
    flat = run_trajectory_shift_eval(use_graph=False)
    graph = run_trajectory_shift_eval(use_graph=True)
    print("Flat store:", flat)
    print("Graph store:", graph)
    print("\nRetrieved both UI segments (ui1 + ui2):")
    print("  Flat:", flat["retrieved_both_ui"])
    print("  Graph:", graph["retrieved_both_ui"])


if __name__ == "__main__":
    main()
