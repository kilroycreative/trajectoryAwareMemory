"""
Long-context evaluation: needle-in-haystack and multi-turn recall.

Validates that the context selector retains relevant content when history is long
and the user asks about specific earlier content. No external benchmark dataset
required; synthetic scenarios.
"""

from context_memory import (
    Segment,
    InMemorySegmentStore,
    LastKTrajectory,
    build_context,
)


def _make_filler_segment(seg_id: str, index: int) -> Segment:
    """Filler segment with minimal overlap to avoid accidental relevance."""
    return Segment(
        id=seg_id,
        text=f"Discussion point {index}: we considered various options and moved on. "
        f"Nothing specific to report for item {index}.",
    )


def run_needle_in_haystack(
    num_filler: int = 20,
    budget_tokens: int = 2000,
) -> dict:
    """
    Needle in haystack: one 'needle' segment (the answer) amid many filler segments.
    User asks a question that only the needle answers. We measure whether the
    needle is in the selected context.
    """
    store = InMemorySegmentStore()
    needle_id = "needle"
    needle_text = (
        "The secret code for the vault is 42. Only this segment contains the code."
    )
    store.add(Segment(id=needle_id, text=needle_text))
    for i in range(num_filler):
        store.add(_make_filler_segment(f"filler_{i}", i))
    traj = LastKTrajectory(k=3)
    traj.update("user: tell me about discussion points")
    result = build_context(
        store,
        traj,
        "What is the secret code for the vault?",
        budget_tokens=budget_tokens,
        use_query_retrieval=True,
    )
    segment_ids = [s.id for s in result.segments]
    needle_in_context = needle_id in segment_ids
    return {
        "needle_in_context": needle_in_context,
        "segment_count": len(result.segments),
        "total_tokens": result.total_tokens,
        "budget_tokens": budget_tokens,
    }


def run_multi_turn_recall(
    num_turns: int = 15,
    budget_tokens: int = 3000,
) -> dict:
    """
    Multi-turn recall: early segment (turn 2) contains the answer; many turns
    follow. User asks about the early content. Measures if we retrieve it.
    """
    store = InMemorySegmentStore()
    # Turn 0–1: setup; turn 2 (id early) has the key info; rest is filler
    store.add(Segment(id="turn0", text="User: Let's plan the project."))
    store.add(Segment(id="turn1", text="Assistant: Sure. What should we track?"))
    early_id = "turn2"
    early_text = (
        "User: We decided the project deadline is March 15, 2026. "
        "That's the date we agreed on."
    )
    store.add(Segment(id=early_id, text=early_text))
    for i in range(3, num_turns):
        store.add(
            _make_filler_segment(f"turn{i}", i)
        )
    traj = LastKTrajectory(k=3)
    traj.update("user: what else should we discuss?")
    traj.update("Assistant: we can discuss timeline next.")
    result = build_context(
        store,
        traj,
        "What deadline did we agree on for the project?",
        budget_tokens=budget_tokens,
        use_query_retrieval=True,
    )
    segment_ids = [s.id for s in result.segments]
    early_in_context = early_id in segment_ids
    return {
        "early_segment_in_context": early_in_context,
        "segment_count": len(result.segments),
        "total_tokens": result.total_tokens,
        "budget_tokens": budget_tokens,
        "num_turns": num_turns,
    }


def main() -> None:
    print("Long-context eval: needle-in-haystack\n")
    r1 = run_needle_in_haystack()
    print("Needle in haystack:", r1)
    print("\nMulti-turn recall:\n")
    r2 = run_multi_turn_recall()
    print("Multi-turn recall:", r2)


if __name__ == "__main__":
    main()
